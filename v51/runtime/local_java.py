"""Offline Java tooling for the 26.4.1 test harness. No downloader or login."""
from pathlib import Path
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import zipfile

VERSION = '26.4.1'
ASM = '9.10.1'

def tool(name):
    home = os.environ.get('JAVA_HOME')
    if home:
        exe = Path(home).expanduser() / 'bin' / (name + ('.exe' if os.name == 'nt' else ''))
    else:
        found = shutil.which(name)
        if not found:
            raise RuntimeError('Set JAVA_HOME to the root of a JDK 25 installation.')
        exe = Path(found)
    if not exe.is_file():
        raise FileNotFoundError(exe)
    return exe.resolve()

def applies(entry):
    system = {'win32':'windows', 'darwin':'osx', 'linux':'linux'}.get(sys.platform)
    arch = platform.machine().lower()
    aliases = {'amd64','x86_64'} if arch in ('amd64','x86_64') else {'aarch64','arm64'} if arch in ('aarch64','arm64') else {arch}
    allow = 'rules' not in entry
    for rule in entry.get('rules',[]):
        spec = rule.get('os',{})
        if spec.get('name',system) != system: continue
        if 'arch' in spec and not any(re.fullmatch(spec['arch'],a) for a in aliases): continue
        if 'version' in spec and not re.search(spec['version'],platform.version()): continue
        if any(rule.get('features',{}).values()): continue
        allow = rule['action']=='allow'
    return allow

def local_artifact(path, meta):
    # Check the local copy against the local launcher metadata.
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.stat().st_size != meta['size']:
        raise ValueError(f'Unexpected file size for {path.name}')
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha1').hexdigest() != meta['sha1']:
            raise ValueError(f'Library mismatch for {path.name}')
    return path

def libraries(home):
    base = home / 'versions' / VERSION
    meta = json.loads((base / (VERSION+'.json')).read_text(encoding='utf-8-sig'))
    if meta.get('id') != VERSION or meta.get('type') != 'release' or 'inheritsFrom' in meta:
        raise ValueError(f'Expected the unmodified launcher installation of Minecraft Java {VERSION}')
    client = local_artifact(base / (VERSION+'.jar'),meta['downloads']['client'])
    with zipfile.ZipFile(client) as z:
        if json.loads(z.read('version.json'))['id'] != VERSION:
            raise ValueError(f'Expected Minecraft Java {VERSION}')
    yield client
    # The launcher can bundle a different ASM version. Use one consistent
    # ASM release for the agent and all of its dependencies.
    libs = (home / 'libraries').resolve()
    for name in ('asm','asm-tree','asm-analysis','asm-commons','asm-util'):
        path = libs / 'org/ow2/asm' / name / ASM / f'{name}-{ASM}.jar'
        if not path.is_file():
            raise FileNotFoundError(f'Missing {name} {ASM}. Supply the full classpath with MC_CLASSPATH if stored elsewhere.')
        yield path
    for item in meta['libraries']:
        if item['name'].startswith('org.ow2.asm:') or not applies(item):
            continue
        art = item['downloads'].get('artifact')
        if not art: continue
        path = (libs / art['path']).resolve()
        if not path.is_relative_to(libs):
            raise ValueError('Library path escapes MC_HOME/libraries')
        yield local_artifact(path,art)

def classpath():
    # Explicit classpath is a complete override, not a list of extras.
    # Resolve paths here because compilation and execution have different cwd.
    raw = os.environ.get('MC_CLASSPATH')
    if raw:
        files = []
        for name in raw.split(os.pathsep):
            if not name:
                raise ValueError('Empty MC_CLASSPATH entry')
            path = Path(name).expanduser().resolve()
            if not path.is_file() or path.suffix.lower() != '.jar':
                raise ValueError('Use one existing JAR per MC_CLASSPATH entry, without wildcards.')
            files.append(path)
    elif os.environ.get('MC_HOME'):
        files = list(libraries(Path(os.environ['MC_HOME']).expanduser().resolve()))
    else:
        raise RuntimeError('Set MC_HOME to a local launcher game directory, or provide MC_CLASSPATH. See BUILD.md.')
    if any(any(c in str(p) for c in ('"', '\r', '\n', os.pathsep)) for p in files):
        raise ValueError('Cannot encode this path in the Java argument file.')
    return os.pathsep.join(map(str,dict.fromkeys(files)))
