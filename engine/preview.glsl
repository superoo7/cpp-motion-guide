layout(std140) uniform Camera {
    vec4 origin,forward,horizontal,vertical,light,horizon,zenith;
    uvec4 settings;
};
uniform bool sky;

#ifdef VERTEX
layout(location=0) in vec3 a;
layout(location=1) in uint paint;
layout(location=2) in vec3 b;
layout(location=3) in uint groupID;
layout(location=4) in vec3 c;
flat out vec3 rgb;
flat out uint objectID;
out vec3 weights;

vec4 project(vec3 p){
    vec3 delta=p-origin.xyz;
    float z=dot(delta,forward.xyz);
    vec2 xy=vec2(dot(delta,horizontal.xyz),dot(delta,vertical.xyz))*horizontal.w;
    xy+=vec2(.5,-.5)*z;
    // GL reads the bottom row first. Flip Y and map D3D clip depth [0,w] to [-w,w].
    return vec4(xy*vec2(2,-2)/vec2(horizon.w,zenith.w),2.0*forward.w-z,z);
}
vec3 castShadow(vec3 p){
    return p-light.xyz*(p.y/light.y)+vec3(0,.004,0);
}
void main(){
    int i=gl_VertexID;
    if(sky){
        gl_Position=vec4(i==2?3:-1,i==1?3:-1,0,1);
        return;
    }
    weights=vec3(0);
    weights[i]=1.;
    vec3 p=i==0?a:i==1?b:c;
    if(settings.y!=0u){
        objectID=0u;
        rgb=vec3(74,73,76);
        bool reject=groupID<=1u||groupID==11u||groupID==10u||groupID==13u||a.y>9.0||a.y<.015;
        reject=reject||dot(castShadow(a)-origin.xyz,forward.xyz)<forward.w
                     ||dot(castShadow(b)-origin.xyz,forward.xyz)<forward.w
                     ||dot(castShadow(c)-origin.xyz,forward.xyz)<forward.w;
        gl_Position=reject?vec4(0,0,0,-1):project(castShadow(p));
    }else{
        objectID=groupID;
        gl_Position=project(p);
        rgb=vec3((paint>>16)&255u,(paint>>8)&255u,paint&255u);
        if(paint<0x1000000u){
            vec3 n=cross(b-a,c-a);
            n/=max(length(n),1.e-10);
            if(dot(n,a-origin.xyz)>0.0)n=-n;
            rgb=rgb*(.52+.14*n.y+.47*max(0.,dot(n,light.xyz)))+vec3(3,5,8);
        }
    }
}
#else
flat in vec3 rgb;
flat in uint objectID;
in vec3 weights;
out vec4 color;

vec3 background(){
    if(settings.x==1u)return vec3(.043,.064,.081);
    if(settings.x>1u)return vec3(0);
    vec2 pix=gl_FragCoord.xy-.5-.5*vec2(horizon.w,zenith.w);
    float a=forward.y+(horizontal.y*pix.x-vertical.y*pix.y)/horizontal.w;
    return floor(mix(horizon.rgb,zenith.rgb,clamp(a*1.8,0.,1.)))/255.;
}
vec3 matte(uint g){
    if(g==0u||g==11u)return vec3(0);
    if(g==1u)return vec3(.10,.15,.2);
    if(g==2u||g==3u)return vec3(.86,.28,.17);
    if(g>=4u&&g<=7u)return vec3(1,.795,.425);
    if(g==8u)return vec3(.16,.85,.83);
    if(g==9u)return vec3(.18,.47,.74);
    if(g==10u||g==14u)return vec3(.51,.30,.64);
    if(g==12u)return vec3(.32,.58,.67);
    return vec3(.94,.46,.13);
}
vec3 surface(){
    float z=1.0/max(gl_FragCoord.w,1.e-12);
    if(settings.x==1u){
        // Recover linear screen distances after clipping, including triangles crossing the eye plane.
        vec3 edges=weights*gl_FragCoord.w;
        vec3 w=edges/max(fwidth(edges),1.e-12);
        float d=min(w.x,min(w.y,w.z));
        bool actor=objectID>=2u&&objectID<=9u;
        float nearFade=1.-smoothstep(1.5,6.,z/origin.w);
        float a=(1.-smoothstep(.10,actor?1.15:.72,d))*(.06+.94*nearFade);
        vec3 ink=mix(vec3(.025,.049,.059),vec3(.063,.109,.125),clamp(rgb.r/235.,0.,1.));
        vec3 lines=actor?mix(matte(objectID),vec3(.93,.96,1),.47):vec3(.28,.46,.53);
        return mix(ink,lines,(actor?.87:.58)*a);
    }
    if(settings.x==2u)return vec3(1./(1.+pow(abs(z/(origin.w*1.07)),2.4)));
    if(settings.x==3u)return matte(objectID);
    float haze=z/(z+vertical.w);
    haze=haze*haze*(2.-haze);
    if(objectID==0u)haze=clamp(1.7*haze,0.,1.);
    return floor(mix(rgb,horizon.rgb,haze))/255.;
}
void main(){
    color=vec4(sky?background():surface(),1);
}
#endif
