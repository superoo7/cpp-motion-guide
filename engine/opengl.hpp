#pragma once
#include <cstddef>
#include <fstream>
#include <iterator>
#include "gl_context.hpp"

// All GL objects belong to this private context and are freed when it closes.
struct Renderer {
    GLContext context;
    GLuint camera,mesh,screen,geometry,pixels[Ring];
    GLint sky;
    static constexpr GLsizeiptr frameBytes=W*H*3;

    static void check(const char* operation){
        auto error=glGetError();
        if(error!=GL_NO_ERROR){
            fprintf(stderr,"OpenGL error 0x%04X during %s\n",error,operation);
            throw runtime_error("OpenGL render failed.");
        }
    }
    static GLuint program(){
        ifstream source("preview.glsl");
        if(!source)throw runtime_error("Cannot open preview.glsl");
        string body(istreambuf_iterator<char>{source},{});
        GLuint id=glCreateProgram();
        char log[4096]{};
        GLint ok;
        for(auto stage:{GL_VERTEX_SHADER,GL_FRAGMENT_SHADER}){
            auto shader=glCreateShader(stage);
            const char* parts[]={"#version 330 core\n",stage==GL_VERTEX_SHADER?"#define VERTEX\n":"",body.c_str()};
            glShaderSource(shader,3,parts,nullptr);
            glCompileShader(shader);
            glGetShaderiv(shader,GL_COMPILE_STATUS,&ok);
            if(!ok){
                glGetShaderInfoLog(shader,sizeof(log),nullptr,log);
                throw runtime_error(string("preview.glsl compile: ")+log);
            }
            glAttachShader(id,shader);
            glDeleteShader(shader);
        }
        glLinkProgram(id);
        glGetProgramiv(id,GL_LINK_STATUS,&ok);
        if(!ok){
            glGetProgramInfoLog(id,sizeof(log),nullptr,log);
            throw runtime_error(string("preview.glsl link: ")+log);
        }
        return id;
    }
    Renderer(){
        fprintf(stderr,"Hardware adapter: %s\n",glGetString(GL_RENDERER));
        GLuint fbo;
        glGenFramebuffers(1,&fbo);
        glBindFramebuffer(GL_FRAMEBUFFER,fbo);
        auto attach=[](GLenum attachment,GLenum format){
            GLuint buffer;
            glGenRenderbuffers(1,&buffer);
            glBindRenderbuffer(GL_RENDERBUFFER,buffer);
            glRenderbufferStorage(GL_RENDERBUFFER,format,W,H);
            glFramebufferRenderbuffer(GL_FRAMEBUFFER,attachment,GL_RENDERBUFFER,buffer);
        };
        attach(GL_COLOR_ATTACHMENT0,GL_RGBA8);
        attach(GL_DEPTH_ATTACHMENT,GL_DEPTH_COMPONENT32F);
        if(glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE)
            throw runtime_error("Cannot create the OpenGL framebuffer.");
        glViewport(0,0,W,H);
        glDisable(GL_DITHER);
        glDepthFunc(GL_GREATER);
        glClearDepth(0);

        auto id=program();
        glUseProgram(id);
        sky=glGetUniformLocation(id,"sky");
        glGenBuffers(1,&camera);
        glBindBuffer(GL_UNIFORM_BUFFER,camera);
        glBufferData(GL_UNIFORM_BUFFER,sizeof(Constants),nullptr,GL_STREAM_DRAW);
        glBindBufferBase(GL_UNIFORM_BUFFER,0,camera);
        glGenVertexArrays(1,&screen);
        glGenVertexArrays(1,&geometry);
        glBindVertexArray(geometry);
        glGenBuffers(1,&mesh);
        glBindBuffer(GL_ARRAY_BUFFER,mesh);
        auto position=[](GLuint i,size_t offset){
            glVertexAttribPointer(i,3,GL_FLOAT,GL_FALSE,sizeof(Triangle),reinterpret_cast<void*>(offset));
        };
        auto label=[](GLuint i,size_t offset){
            glVertexAttribIPointer(i,1,GL_UNSIGNED_INT,sizeof(Triangle),reinterpret_cast<void*>(offset));
        };
        position(0,offsetof(Triangle,a));label(1,offsetof(Triangle,color));
        position(2,offsetof(Triangle,b));label(3,offsetof(Triangle,group));
        position(4,offsetof(Triangle,c));
        for(int i=0;i<5;i++){
            glEnableVertexAttribArray(i);
            glVertexAttribDivisor(i,1);
        }
        glGenBuffers(Ring,pixels);
        for(auto buffer:pixels){
            glBindBuffer(GL_PIXEL_PACK_BUFFER,buffer);
            glBufferData(GL_PIXEL_PACK_BUFFER,frameBytes,nullptr,GL_STREAM_READ);
        }
        check("initialization");
    }
    void draw(const FramePacket& p,int slot){
        auto c=p.constants;
        glBufferSubData(GL_UNIFORM_BUFFER,0,sizeof(c),&c);
        glDisable(GL_DEPTH_TEST);
        glBindVertexArray(screen);
        glUniform1i(sky,1);
        glDrawArrays(GL_TRIANGLES,0,3);
        if(!p.data.empty()){
            glClear(GL_DEPTH_BUFFER_BIT);
            glEnable(GL_DEPTH_TEST);
            glBindVertexArray(geometry);
            glUniform1i(sky,0);
            glBufferData(GL_ARRAY_BUFFER,p.data.size()*sizeof(Triangle),p.data.data(),GL_STREAM_DRAW);
            if(c.sun.w>0&&c.layer==0){
                c.shadow=1;
                glBufferSubData(GL_UNIFORM_BUFFER,0,sizeof(c),&c);
                glDrawArraysInstanced(GL_TRIANGLES,0,3,GLsizei(p.data.size()));
                c.shadow=0;
                glBufferSubData(GL_UNIFORM_BUFFER,0,sizeof(c),&c);
            }
            glDrawArraysInstanced(GL_TRIANGLES,0,3,GLsizei(p.data.size()));
        }
        glBindBuffer(GL_PIXEL_PACK_BUFFER,pixels[slot]);
        glReadPixels(0,0,W,H,GL_RGB,GL_UNSIGNED_BYTE,nullptr);
        check("drawing or reading a frame");
    }
    void read(int slot,vector<unsigned char>& out){
        glBindBuffer(GL_PIXEL_PACK_BUFFER,pixels[slot]);
        out.resize(frameBytes);
        glGetBufferSubData(GL_PIXEL_PACK_BUFFER,0,frameBytes,out.data());
        check("pixel readback");
    }
};
