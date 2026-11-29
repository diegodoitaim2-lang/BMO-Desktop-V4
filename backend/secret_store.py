"""Windows CurrentUser DPAPI secrets; plaintext exists only during legacy migration.

DPAPI protects against reading the file as another Windows user. It does not
isolate against malware already running as the same user. No plaintext fallback
is used for writes, and corrupt stores never silently become empty credentials.
"""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
from contextlib import contextmanager
from backend.storage import atomic_write

MAGIC = b'BMO-DPAPI-v1\n'


class SecretStoreError(RuntimeError):
    pass


@contextmanager
def vault_lock(path):
    with open(str(path) + '.lock', 'a+b') as handle:
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        # Closing the file releases the OS lock, including on exceptions.
        yield


class _Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]


def _crypt(data: bytes, *, decrypt=False) -> bytes:
    if os.name != 'nt':
        raise SecretStoreError('O cofre de credenciais desta versao requer a protecao DPAPI do Windows.')
    buffer = ctypes.create_string_buffer(data)
    source = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    target = _Blob()
    library = ctypes.WinDLL('crypt32', use_last_error=True)
    function = library.CryptUnprotectData if decrypt else library.CryptProtectData
    function.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p,
                         ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
    function.restype = wintypes.BOOL
    # CRYPTPROTECT_UI_FORBIDDEN; default scope is the current Windows user.
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise SecretStoreError('Nao foi possivel acessar o cofre de credenciais com este usuario do Windows.')
    free = ctypes.WinDLL('kernel32').LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        free(target.data)


def _validate(values):
    if not isinstance(values, dict) or any(not isinstance(k, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', k)
                                          or not isinstance(v, str) or '\x00' in v for k, v in values.items()):
        raise SecretStoreError('O arquivo de credenciais tem formato invalido; os dados foram preservados.')
    return {k: v for k, v in values.items() if v.strip()}


def _parse_legacy(path):
    values = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                values[key.strip()] = value.strip().strip('"')
    return _validate(values)


class SecretStore:
    def __init__(self, legacy_path):
        self.legacy = Path(legacy_path)
        self.path = self.legacy.with_suffix('.dpapi')

    def _read(self):
        if not self.path.exists():
            return {}
        try:
            value = self.path.read_bytes()
            if not value.startswith(MAGIC):
                raise ValueError()
            return _validate(json.loads(_crypt(value[len(MAGIC):], decrypt=True)))
        except SecretStoreError:
            raise
        except Exception:
            raise SecretStoreError('O cofre de credenciais esta danificado. Os arquivos foram preservados para recuperacao.') from None

    def _write(self, values):
        values = _validate(values)
        encrypted = MAGIC + _crypt(json.dumps(values, ensure_ascii=False).encode('utf-8'))
        # Verify encryption before replacing any existing data or deleting legacy.
        if _validate(json.loads(_crypt(encrypted[len(MAGIC):], decrypt=True))) != values:
            raise SecretStoreError('Falha ao verificar a protecao das credenciais; arquivo anterior preservado.')
        if self.path.exists():
            atomic_write(self.path.with_suffix('.dpapi.bak'), self.path.read_bytes())
        atomic_write(self.path, encrypted)
        if self._read() != values:
            raise SecretStoreError('Falha ao verificar a persistencia das credenciais.')

    def load(self, *, migrate=True):
        if not self.path.exists() and not self.legacy.exists():
            return {}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with vault_lock(self.path):
            current = self._read()
            legacy = _parse_legacy(self.legacy)
            if legacy and os.name == 'nt' and migrate:
                # A completed vault is newer than a leftover legacy file after a crash.
                current = {**legacy, **current}
                self._write(current)
                self.legacy.unlink(missing_ok=True)
            else:
                current = {**legacy, **current}
            from backend.security import register_secrets
            register_secrets(current.values())
            return current

    def save(self, values):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with vault_lock(self.path):
            self._read()  # A corrupt existing vault must not be overwritten silently.
            self._write(values)
            self.legacy.unlink(missing_ok=True)
        from backend.security import register_secrets
        register_secrets(values.values())

    def update(self, values):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with vault_lock(self.path):
            current = {**_parse_legacy(self.legacy), **self._read(), **values}
            self._write(current)
            self.legacy.unlink(missing_ok=True)
        from backend.security import register_secrets
        register_secrets(current.values())


def load_env_file(path):
    return SecretStore(path).load()


def migrate_profile_secrets(home):
    if os.name != 'nt':
        return
    home=Path(home).resolve()
    for path in [home/'config/secrets.env', *home.glob('backups/**/secrets.env')]:
        if path.resolve().is_relative_to(home):
            SecretStore(path).load()
    from backend.config_secrets import protect_config
    from backend.storage import atomic_json
    for name in ('nanobot_config.json','nanobot_runtime_config.json'):
        for path in [home/'config'/name,*home.glob('backups/**/'+name)]:
            if path.exists() and path.resolve().is_relative_to(home):
                original=json.loads(path.read_text(encoding='utf-8-sig'))
                protected=protect_config(original,path)
                if protected!=original:
                    atomic_json(path,protected)
