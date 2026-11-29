"""Persist SDK credential fields as environment references to the Windows vault."""
import hashlib
import re
from backend.secret_store import SecretStore


def protect_config(value, path):
    secrets = {}
    def walk(item, keys=(), private=False):
        if isinstance(item, dict):
            result={}
            for key, child in item.items():
                normalized=re.sub('[^a-z]','',str(key).lower())
                sensitive=private or normalized=='proxy' or any(word in normalized for word in ('apikey','password','secret','token','authorization','privatekey'))
                result[key]=walk(child,(*keys,str(key)),sensitive or (str(key)=='env' and 'mcpServers' in keys))
            return result
        if isinstance(item,list):
            return [walk(child,(*keys,str(i)),private) for i,child in enumerate(item)]
        if private and isinstance(item,str) and item and not re.fullmatch(r'\$\{[A-Za-z_][A-Za-z0-9_]*\}',item):
            name='BMO_SECRET_'+hashlib.sha256((path.name+'/'+ '/'.join(keys)).encode()).hexdigest()[:24].upper()
            secrets[name]=item
            return '${'+name+'}'
        return item
    protected=walk(value)
    if secrets:
        SecretStore(path.parent/'secrets.env').update(secrets)
    return protected
