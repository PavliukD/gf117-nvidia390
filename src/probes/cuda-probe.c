/* CUDA Driver API 9.1 ABI, resolved locally; no toolkit or clock writes. */
#define _POSIX_C_SOURCE 200809L
#include <dlfcn.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef unsigned long long DevicePtr;
#define API(name, args) static int (*name) args
API(cuInit,(unsigned)); API(cuDeviceGetByPCIBusId,(int *,const char *));
API(cuDeviceGetName,(char *,int,int)); API(cuCtxCreate_v2,(void **,unsigned,int));
API(cuCtxDestroy_v2,(void *)); API(cuMemAlloc_v2,(DevicePtr *,size_t));
API(cuMemFree_v2,(DevicePtr)); API(cuMemGetInfo_v2,(size_t *,size_t *)); API(cuMemcpyHtoD_v2,(DevicePtr,const void *,size_t));
API(cuMemcpyDtoH_v2,(void *,DevicePtr,size_t)); API(cuModuleLoadData,(void **,const void *));
API(cuModuleGetFunction,(void **,void *,const char *)); API(cuModuleUnload,(void *));
API(cuLaunchKernel,(void *,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,void *,void **,void **));
API(cuCtxSynchronize,(void));
#define LOAD(name) do { *(void **)(&name)=dlsym(lib,#name); if(!name){fprintf(stderr,"missing %s\n",#name);return 2;} }while(0)
#define CHECK(expr) do { int rc=(expr); if(rc){fprintf(stderr,"%s failed CUDA=%d\n",#expr,rc);goto cleanup;} }while(0)
static volatile sig_atomic_t stop_requested;
static void request_stop(int sig){(void)sig;stop_requested=1;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
static const char ptx[]=
".version 3.2\n.target sm_20\n.address_size 64\n"
".visible .entry load(.param .u64 output){\n"
".reg .u32 %r<9>; .reg .u64 %d<4>; .reg .pred %p;\n"
"ld.param.u64 %d0,[output]; mov.u32 %r0,%ctaid.x; mov.u32 %r1,%ntid.x;\n"
"mov.u32 %r2,%tid.x; mad.lo.u32 %r3,%r0,%r1,%r2; mov.u32 %r4,%r3; mov.u32 %r5,0;\n"
"again: mad.lo.u32 %r4,%r4,1664525,1013904223; add.u32 %r5,%r5,1;\n"
"setp.lt.u32 %p,%r5,512; @%p bra again; mul.wide.u32 %d1,%r3,4;\n"
"add.u64 %d2,%d0,%d1; st.global.u32 [%d2],%r4; ret; }\n";
int main(int argc,char **argv){
    struct sigaction action={0};action.sa_handler=request_stop;sigemptyset(&action.sa_mask);sigaction(SIGTERM,&action,NULL);
    unsigned context_flags=0;
    if(argc==3&&!strcmp(argv[2],"--blocking-sync")){context_flags=4;argc--;}
    double seconds=12;
    int init_only=argc==2 && !strcmp(argv[1],"--init-only");
    int memory_only=argc==2 && !strcmp(argv[1],"--memory-only");
    if(argc>2){fprintf(stderr,"usage: %s [seconds 1..1800 | --init-only | --memory-only] [--blocking-sync]\n",argv[0]);return 2;}
    if(argc==2 && !init_only && !memory_only){char *end;seconds=strtod(argv[1],&end);if(*end||!(seconds>=1&&seconds<=1800))return 2;}
    setvbuf(stdout,NULL,_IOLBF,0);
    void *lib=dlopen("libcuda.so.1",RTLD_NOW|RTLD_LOCAL);
    if(!lib){fprintf(stderr,"libcuda: %s\n",dlerror());return 2;}
    LOAD(cuInit);LOAD(cuDeviceGetByPCIBusId);LOAD(cuDeviceGetName);LOAD(cuCtxCreate_v2);
    LOAD(cuCtxDestroy_v2);LOAD(cuMemAlloc_v2);LOAD(cuMemFree_v2);LOAD(cuMemGetInfo_v2);LOAD(cuMemcpyHtoD_v2);
    LOAD(cuMemcpyDtoH_v2);LOAD(cuModuleLoadData);LOAD(cuModuleGetFunction);
    LOAD(cuModuleUnload);LOAD(cuLaunchKernel);LOAD(cuCtxSynchronize);
    int status=1,device;void *ctx=NULL,*module=NULL,*function=NULL;DevicePtr memory=0;
    const size_t bytes=128u*1024u*1024u;uint32_t *host=NULL,*back=NULL;
    printf("stage=cuInit\n");CHECK(cuInit(0));
    printf("cuInit_verified=yes\n");
    if(init_only){status=0;goto cleanup;}
    CHECK(cuDeviceGetByPCIBusId(&device,"0000:01:00.0"));
    char name[256]={0};CHECK(cuDeviceGetName(name,sizeof(name),device));printf("device=%s pci=0000:01:00.0\n",name);
    printf("context_flags=%u scheduling=%s\n",context_flags,context_flags?"blocking-sync":"auto");
    CHECK(cuCtxCreate_v2(&ctx,context_flags,device));
    if(memory_only){
        size_t available,total;CHECK(cuMemGetInfo_v2(&available,&total));
        const size_t chunk=32u*1024u*1024u;
        size_t capacity=total/4*3;
        if(available<=256u*1024u*1024u){fprintf(stderr,"insufficient free VRAM\n");goto cleanup;}
        if(capacity>available-256u*1024u*1024u)capacity=available-256u*1024u*1024u;
        capacity=capacity/chunk*chunk;
        if(capacity<512u*1024u*1024u){fprintf(stderr,"VRAM test budget below 512MiB\n");goto cleanup;}
        CHECK(cuMemAlloc_v2(&memory,capacity));host=malloc(chunk);back=malloc(chunk);
        if(!host||!back)goto cleanup;
        printf("vram_total=%zu free_before=%zu allocation=%zu passes=2\n",total,available,capacity);
        for(unsigned pass=0;pass<2;pass++){
            for(size_t offset=0;offset<capacity;offset+=chunk){
                for(size_t i=0;i<chunk/4;i++)host[i]=((uint32_t)(offset/4+i)*2654435761u)^(pass?0xa5a5a5a5u:0x5a5a5a5au);
                CHECK(cuMemcpyHtoD_v2(memory+offset,host,chunk));
            }
            for(size_t offset=0;offset<capacity;offset+=chunk){
                CHECK(cuMemcpyDtoH_v2(back,memory+offset,chunk));
                for(size_t i=0;i<chunk/4;i++){
                    uint32_t expected=((uint32_t)(offset/4+i)*2654435761u)^(pass?0xa5a5a5a5u:0x5a5a5a5au);
                    if(back[i]!=expected){fprintf(stderr,"VRAM mismatch pass=%u word=%zu\n",pass,offset/4+i);goto cleanup;}
                }
            }
            printf("vram_pass=%u verified_bytes=%zu\n",pass+1,capacity);
        }
        printf("vram_verified=yes\n");status=0;goto cleanup;
    }
    CHECK(cuMemAlloc_v2(&memory,bytes));
    host=malloc(bytes);back=malloc(bytes);if(!host||!back)goto cleanup;
    for(size_t i=0;i<bytes/4;i++)host[i]=(uint32_t)i*2654435761u;
    double start=now();CHECK(cuMemcpyHtoD_v2(memory,host,bytes));double upload=now()-start;
    start=now();CHECK(cuMemcpyDtoH_v2(back,memory,bytes));double download=now()-start;
    if(memcmp(host,back,bytes)){fprintf(stderr,"128MiB roundtrip mismatch\n");goto cleanup;}
    printf("roundtrip_bytes=%zu verified=yes upload_GBs=%.4f download_GBs=%.4f\n",bytes,bytes/upload/1e9,bytes/download/1e9);
    CHECK(cuModuleLoadData(&module,ptx));CHECK(cuModuleGetFunction(&function,module,"load"));
    unsigned dispatches=0;void *params[]={&memory};start=now();double checkpoint=start;
    do{CHECK(cuLaunchKernel(function,4096,1,1,64,1,1,0,NULL,params,NULL));CHECK(cuCtxSynchronize());dispatches++;if(now()-checkpoint>=5){printf("load_checkpoint elapsed_s=%.3f dispatches=%u\n",now()-start,dispatches);checkpoint=now();}}while(!stop_requested&&now()-start<seconds);
    double kernel_elapsed=now()-start;
    if(stop_requested)printf("requested_stop=yes; GPU dispatch stopped; verifying final results\n");
    CHECK(cuMemcpyDtoH_v2(back,memory,262144u*4));
    for(uint32_t i=0;i<262144u;i++){uint32_t expected=i;for(unsigned j=0;j<512;j++)expected=expected*1664525u+1013904223u;
        if(back[i]!=expected){fprintf(stderr,"compute mismatch index=%u\n",i);goto cleanup;}}
    printf("compute_verified=yes checked=262144 dispatches=%u elapsed_s=%.3f kernel_elapsed_s=%.3f\n",dispatches,now()-start,kernel_elapsed);status=0;
cleanup:
    if(module&&cuModuleUnload(module))status=1;
    if(memory&&cuMemFree_v2(memory))status=1;
    if(ctx&&cuCtxDestroy_v2(ctx))status=1;
    free(back);free(host);dlclose(lib);return status;
}
