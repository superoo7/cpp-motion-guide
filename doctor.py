"""Check local prerequisites without installing anything or submitting a job."""
import hashlib,os,platform,shutil,subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
failed=[]
def report(label,ok,hint,detail=''):
    print((' OK  ' if ok else 'FIX  ')+label+('   '+detail if ok and detail else ''))
    if not ok:failed.append(hint)
def text(program,*args):
    try:
        p=sp.run([str(program),*args],cwd=root,capture_output=True,encoding='utf8',errors='replace',timeout=15)
        return p.stdout.strip() if p.returncode==0 else ''
    except (OSError,sp.TimeoutExpired):return ''
def windows():
    report('Windows x64',os.name=='nt' and platform.machine().lower() in ('amd64','x86_64'),'Use a 64-bit Windows system with Direct3D feature level 11 or higher.')
    tool=Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Microsoft Visual Studio/Installer/vswhere.exe'
    compiler=text(tool,'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath')
    available=(bool(compiler) and (Path(compiler)/'VC/Auxiliary/Build/vcvars64.bat').is_file()) or bool(shutil.which('cl'))
    report('MSVC x64',available,'Install Visual Studio Build Tools, including Desktop development with C++ and the Windows SDK, or open an x64 Native Tools Command Prompt.')
def opengl():
    from guide import opengl_tools
    cxx,libs=opengl_tools()
    mac=sys.platform=='darwin'
    hint='Install the Xcode Command Line Tools with xcode-select --install.' if mac else 'Install a C++17 compiler and the OpenGL and EGL development packages (g++, libgl-dev and libegl-dev on Ubuntu).'
    if not shutil.which(cxx[0]):
        report('C++ compiler',False,hint+' Set CXX to the compiler path if needed.')
        return
    with tempfile.TemporaryDirectory() as tmp:
        probe='#include "gl_context.hpp"\nint main(){GLContext ctx;return !glGetString(GL_RENDERER);}'
        try:
            sp.run([*cxx,'-x','c++','-',*libs,'-o',Path(tmp)/'probe'],input=probe,text=True,check=True,timeout=30)
            available=True
        except (OSError,sp.CalledProcessError,sp.TimeoutExpired):available=False
    report('C++17 and '+('OpenGL framework' if mac else 'desktop GL and EGL'),available,hint,cxx[0])
def run():
    report('Python 3.9+',sys.version_info>=(3,9),'Use Python 3.9 or newer.',platform.python_version())
    if os.name=='nt':windows()
    elif sys.platform in ('darwin','linux'):opengl()
    else:report('Platform',False,'Use Windows x64, macOS or Linux.')
    encoders=text('ffmpeg','-hide_banner','-encoders')
    report('FFmpeg with libx264',any(' libx264 ' in line for line in encoders.splitlines()),'Put a build of FFmpeg that includes the libx264 encoder on PATH.')
    report('FFprobe',text('ffprobe','-version').startswith('ffprobe version'),'Add FFprobe to PATH alongside FFmpeg.')
    entries=(root/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
    for entry in entries:
        h,name=entry.split('  ',1)
        f=root/name
        if not f.is_file() or h!=hashlib.sha256(f.read_bytes()).hexdigest():
            print('NOTE  Different from the distributed file   '+name)
    if failed:
        for item in failed:print('  '+item)
        return 1
    command='python' if os.name=='nt' else 'python3'
    print(f'Run {command} guide.py starter to test the graphics driver, video encoder and playback file together.')
    return 0
if __name__=='__main__':sys.exit(run())
