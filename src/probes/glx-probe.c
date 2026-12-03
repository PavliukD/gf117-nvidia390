#define GL_GLEXT_PROTOTYPES
#define _POSIX_C_SOURCE 200809L
#include <GL/gl.h>
#include <GL/glx.h>
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
static int active_vt(Display *display){
 Atom actual;int format;unsigned long count,left;unsigned char *value=NULL;
 Atom property=XInternAtom(display,"XFree86_VT",True);
 if(property==None)return 0;
 if(XGetWindowProperty(display,DefaultRootWindow(display),property,0,1,False,XA_INTEGER,&actual,&format,&count,&left,&value)!=Success)return 0;
 int vt=(value&&format==32&&count==1)?(int)*(long*)value:0;if(value)XFree(value);
 FILE *f=fopen("/sys/class/tty/tty0/active","r");int active=0;if(!f)return 0;int matched=fscanf(f,"tty%d",&active);fclose(f);return matched==1&&vt>0&&active==vt;
}
static int viewable(Display *display,Window window,XWindowAttributes *attributes){
 double deadline=now()+30;
 do{
  while(XPending(display)){XEvent event;XNextEvent(display,&event);if(event.type==DestroyNotify)return 0;}
  if(!XGetWindowAttributes(display,window,attributes))return 0;
  if(active_vt(display)&&attributes->map_state==IsViewable&&attributes->width>=32&&attributes->height>=32)return 1;
  struct timespec delay={0,10000000};nanosleep(&delay,NULL);
 }while(now()<deadline);
 fprintf(stderr,"window not viewable on active VT within30s\n");return 0;
}
int main(void){
 Display *d=XOpenDisplay(NULL);if(!d){fprintf(stderr,"XOpenDisplay failed\n");return 2;}
 int opcode,event,error,major=0,minor=0,count=0;
 setvbuf(stdout,NULL,_IOLBF,0);
 printf("GLX_extension=%d\n",XQueryExtension(d,"GLX",&opcode,&event,&error));
 printf("GLX_version_ok=%d\n",glXQueryVersion(d,&major,&minor));
 printf("GLX_version=%d.%d\n",major,minor);
 const char *vendor=glXQueryServerString(d,DefaultScreen(d),GLX_VENDOR);
 printf("GLX_server_vendor=%s\n",vendor?vendor:"NULL");
 GLXFBConfig *configs=glXGetFBConfigs(d,DefaultScreen(d),&count);
 printf("GLX_fbconfigs=%d\n",count);if(configs)XFree(configs);
 int attrs[]={GLX_RGBA,GLX_RED_SIZE,8,GLX_GREEN_SIZE,8,GLX_BLUE_SIZE,8,GLX_DOUBLEBUFFER,None};
 XVisualInfo *v=glXChooseVisual(d,DefaultScreen(d),attrs);if(!v)return 2;
 Colormap cmap=XCreateColormap(d,RootWindow(d,v->screen),v->visual,AllocNone);
 XSetWindowAttributes wa={.colormap=cmap,.event_mask=ExposureMask|StructureNotifyMask};
 Window w=XCreateWindow(d,RootWindow(d,v->screen),100,100,640,480,0,v->depth,InputOutput,v->visual,CWColormap|CWEventMask,&wa);
 XStoreName(d,w,"GF117 OpenGL validation");XMapWindow(d,w);XSync(d,False);XWindowAttributes drawable;if(!viewable(d,w,&drawable))return 3;
 GLXContext c=glXCreateContext(d,v,NULL,True);if(!c||!glXMakeCurrent(d,w,c))return 2;
 const char *renderer=(const char*)glGetString(GL_RENDERER);printf("renderer=%s\nversion=%s\ndirect=%d\n",renderer,glGetString(GL_VERSION),glXIsDirect(d,c));
 if(!renderer||!strstr(renderer,"GeForce 820M")||!glXIsDirect(d,c)){fprintf(stderr,"unexpected renderer\n");return 3;}
 const size_t bytes=32u*1024u*1024u;unsigned char *in=malloc(bytes),*out=malloc(bytes);if(!in||!out)return 2;
 for(size_t i=0;i<bytes;i++)in[i]=(unsigned char)(i*13+i/251);
 GLuint b[2];glGenBuffers(2,b);glBindBuffer(GL_COPY_READ_BUFFER,b[0]);glBufferData(GL_COPY_READ_BUFFER,bytes,in,GL_STATIC_COPY);glBindBuffer(GL_COPY_WRITE_BUFFER,b[1]);glBufferData(GL_COPY_WRITE_BUFFER,bytes,NULL,GL_STATIC_COPY);glCopyBufferSubData(GL_COPY_READ_BUFFER,GL_COPY_WRITE_BUFFER,0,0,bytes);glFinish();if(glGetError()!=GL_NO_ERROR)return 3;
 glGetBufferSubData(GL_COPY_WRITE_BUFFER,0,bytes,out);
 if(memcmp(in,out,bytes)||glGetError()!=GL_NO_ERROR){fprintf(stderr,"initial GL buffer copy failed\n");return 3;}
 printf("initial_buffer_copy_verified=yes\n");
 unsigned frames=0;double start=now();
 do{
  if(!viewable(d,w,&drawable))return 3;
  glViewport(0,0,drawable.width,drawable.height);glDrawBuffer(GL_BACK);glReadBuffer(GL_BACK);
  glClearColor(0,0,1,1);glClear(GL_COLOR_BUFFER_BIT);
  glBegin(GL_TRIANGLES);glColor3f(1,0,0);glVertex2f(-0.75f,-0.75f);glVertex2f(0.75f,-0.75f);glVertex2f(0,0.75f);glEnd();
  unsigned char center[4]={0},corner[4]={0};glPixelStorei(GL_PACK_ALIGNMENT,1);glReadPixels(drawable.width/2,drawable.height/2,1,1,GL_RGB,GL_UNSIGNED_BYTE,center);glReadPixels(1,1,1,1,GL_RGB,GL_UNSIGNED_BYTE,corner);
  if(!active_vt(d))continue;
  if(center[0]<250||center[1]>5||center[2]>5||corner[0]>5||corner[1]>5||corner[2]<250||glGetError()!=GL_NO_ERROR){XWindowAttributes diagnostic;XGetWindowAttributes(d,w,&diagnostic);fprintf(stderr,"frame verification failed center=%u,%u,%u corner=%u,%u,%u map_state=%d size=%dx%d frames=%u\n",center[0],center[1],center[2],corner[0],corner[1],corner[2],diagnostic.map_state,diagnostic.width,diagnostic.height,frames);return 3;}
  glXSwapBuffers(d,w);frames++;if(frames==1)printf("frame_ready_before_suspend=yes retained_buffers_bytes=%zu\n",bytes*2);
 }while(now()-start<15);
 printf("render_frames=%u elapsed_s=%.3f frame_pixels_verified=yes\n",frames,now()-start);
 glBindBuffer(GL_COPY_READ_BUFFER,b[0]);glGetBufferSubData(GL_COPY_READ_BUFFER,0,bytes,out);
 if(memcmp(in,out,bytes)||glGetError()!=GL_NO_ERROR){fprintf(stderr,"retained source buffer mismatch\n");return 3;}
 glBindBuffer(GL_COPY_WRITE_BUFFER,b[1]);glGetBufferSubData(GL_COPY_WRITE_BUFFER,0,bytes,out);
 GLenum retained_error=glGetError();
 if(memcmp(in,out,bytes)||retained_error!=GL_NO_ERROR){size_t mismatch=0;while(mismatch<bytes&&in[mismatch]==out[mismatch])mismatch++;fprintf(stderr,"GL buffer verification failed offset=%zu expected=%u actual=%u gl_error=0x%x\n",mismatch,mismatch<bytes?in[mismatch]:0,mismatch<bytes?out[mismatch]:0,retained_error);return 3;}
 printf("buffer_copy_bytes=%zu verified=yes retained_before_render=yes\n",bytes);free(in);free(out);glDeleteBuffers(2,b);
 glXMakeCurrent(d,None,NULL);glXDestroyContext(d,c);XDestroyWindow(d,w);XFreeColormap(d,cmap);XFree(v);XCloseDisplay(d);return 0;
}
