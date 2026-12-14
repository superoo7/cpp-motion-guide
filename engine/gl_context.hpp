#pragma once
#include <stdexcept>
#include <string>

#ifdef __APPLE__
#define GL_SILENCE_DEPRECATION
#include <OpenGL/OpenGL.h>
#include <OpenGL/gl3.h>

struct GLContext {
    CGLContextObj context=nullptr;
    GLContext(){
        CGLPixelFormatAttribute attrs[]={
            kCGLPFAOpenGLProfile,CGLPixelFormatAttribute(kCGLOGLPVersion_GL4_Core),
            kCGLPFAAccelerated,kCGLPFAAllowOfflineRenderers,CGLPixelFormatAttribute(0)};
        CGLPixelFormatObj format=nullptr;
        GLint count;
        auto error=CGLChoosePixelFormat(attrs,&format,&count);
        if(error)throw std::runtime_error(std::string("CGL pixel format: ")+CGLErrorString(error));
        if(!format)throw std::runtime_error("CGL needs access to an accelerated OpenGL 4.1 device.");
        error=CGLCreateContext(format,nullptr,&context);
        CGLReleasePixelFormat(format);
        if(!error)error=CGLSetCurrentContext(context);
        if(error){
            if(context)CGLReleaseContext(context);
            throw std::runtime_error(std::string("CGL context: ")+CGLErrorString(error));
        }
    }
    ~GLContext(){
        CGLSetCurrentContext(nullptr);
        CGLReleaseContext(context);
    }
};
#else
#define GL_GLEXT_PROTOTYPES
#include <GL/glcorearb.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <vector>

struct GLContext {
    EGLDisplay display=EGL_NO_DISPLAY;
    EGLContext context=EGL_NO_CONTEXT;
    EGLSurface surface=EGL_NO_SURFACE;
    bool open(EGLDisplay d){
        if(d==EGL_NO_DISPLAY||!eglInitialize(d,nullptr,nullptr))return false;
        const EGLint configAttrs[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_BIT,EGL_NONE};
        const EGLint contextAttrs[]={EGL_CONTEXT_MAJOR_VERSION_KHR,3,EGL_CONTEXT_MINOR_VERSION_KHR,3,
            EGL_CONTEXT_OPENGL_PROFILE_MASK_KHR,EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT_KHR,EGL_NONE};
        const EGLint surfaceAttrs[]={EGL_WIDTH,1,EGL_HEIGHT,1,EGL_NONE};
        EGLConfig config;
        EGLint count;
        if(eglChooseConfig(d,configAttrs,&config,1,&count)&&count){
            surface=eglCreatePbufferSurface(d,config,surfaceAttrs);
            context=eglCreateContext(d,config,EGL_NO_CONTEXT,contextAttrs);
            if(surface!=EGL_NO_SURFACE&&context!=EGL_NO_CONTEXT&&eglMakeCurrent(d,surface,surface,context)){
                display=d;
                return true;
            }
        }
        std::fprintf(stderr,"EGL device setup failed (0x%04X)\n",eglGetError());
        eglTerminate(d);
        return false;
    }
    GLContext(){
        if(!eglBindAPI(EGL_OPENGL_API))throw std::runtime_error("EGL cannot bind desktop OpenGL.");
        auto platform=reinterpret_cast<PFNEGLGETPLATFORMDISPLAYEXTPROC>(eglGetProcAddress("eglGetPlatformDisplayEXT"));
        auto query=reinterpret_cast<PFNEGLQUERYDEVICESEXTPROC>(eglGetProcAddress("eglQueryDevicesEXT"));
        auto deviceString=reinterpret_cast<PFNEGLQUERYDEVICESTRINGEXTPROC>(eglGetProcAddress("eglQueryDeviceStringEXT"));
        const char* force=std::getenv("LIBGL_ALWAYS_SOFTWARE");
        const bool software=force&&(!strcasecmp(force,"true")||!strcasecmp(force,"yes")||
                                   !strcasecmp(force,"on")||!std::strcmp(force,"1"));
        EGLint count=0;
        if(platform&&query&&query(0,nullptr,&count)&&count){
            std::vector<EGLDeviceEXT> devices(count);
            if(query(count,devices.data(),&count)){
                for(int i=0;i<count;i++){
                    if(software){
                        auto extensions=deviceString?deviceString(devices[i],EGL_EXTENSIONS):nullptr;
                        if(!extensions||!std::strstr(extensions,"EGL_MESA_device_software"))continue;
                    }
                    if(open(platform(EGL_PLATFORM_DEVICE_EXT,devices[i],nullptr)))return;
                }
            }
        }
        if(software)throw std::runtime_error("LIBGL_ALWAYS_SOFTWARE requires a Mesa software EGL device.");
        if(platform&&open(platform(EGL_PLATFORM_SURFACELESS_MESA,EGL_DEFAULT_DISPLAY,nullptr)))return;
        throw std::runtime_error("No headless EGL device supports desktop OpenGL 3.3. Check GPU access and the EGL driver.");
    }
    ~GLContext(){
        eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
        eglDestroyContext(display,context);
        eglDestroySurface(display,surface);
        eglTerminate(display);
    }
};
#endif
