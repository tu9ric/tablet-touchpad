#define _GNU_SOURCE
#include <wayland-client.h>
#include <sys/mman.h>
#include <poll.h>
#include <unistd.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "ext-workspace-v1.h"
#include "ext-image-capture-source-v1.h"
#include "ext-image-copy-capture-v1.h"
#include "hyprland-workspace-image-capture-source-v1.h"
static struct wl_display *display;
static struct wl_shm *shm;
static struct ext_workspace_manager_v1 *workspaces;
static struct ext_image_copy_capture_manager_v1 *copies;
static struct hyprland_workspace_image_capture_source_manager_v1 *sources;
struct workspace {struct ext_workspace_handle_v1 *handle;char *name;int removed;};
static struct workspace entries[256];static int count;
static uint32_t width,height,format,transform;static int configured,finished,success,have_format;
static void ws_id(void*d,struct ext_workspace_handle_v1*w,const char*s){}
static void ws_name(void*d,struct ext_workspace_handle_v1*w,const char*s){struct workspace*e=d;free(e->name);e->name=strdup(s);}
static void ws_coords(void*d,struct ext_workspace_handle_v1*w,struct wl_array*a){}
static void ws_uint(void*d,struct ext_workspace_handle_v1*w,uint32_t v){}
static void ws_removed(void*d,struct ext_workspace_handle_v1*w){((struct workspace*)d)->removed=1;}
static const struct ext_workspace_handle_v1_listener ws_listener={.id=ws_id,.name=ws_name,.coordinates=ws_coords,.state=ws_uint,.capabilities=ws_uint,.removed=ws_removed};
static void group_uint(void*d,struct ext_workspace_group_handle_v1*g,uint32_t v){}
static void group_output(void*d,struct ext_workspace_group_handle_v1*g,struct wl_output*o){}
static void group_workspace(void*d,struct ext_workspace_group_handle_v1*g,struct ext_workspace_handle_v1*w){}
static void group_removed(void*d,struct ext_workspace_group_handle_v1*g){}
static const struct ext_workspace_group_handle_v1_listener group_listener={.capabilities=group_uint,.output_enter=group_output,.output_leave=group_output,.workspace_enter=group_workspace,.workspace_leave=group_workspace,.removed=group_removed};
static void manager_group(void*d,struct ext_workspace_manager_v1*m,struct ext_workspace_group_handle_v1*g){ext_workspace_group_handle_v1_add_listener(g,&group_listener,NULL);}
static void manager_workspace(void*d,struct ext_workspace_manager_v1*m,struct ext_workspace_handle_v1*w){if(count>=256)return;struct workspace*e=&entries[count++];e->handle=w;ext_workspace_handle_v1_add_listener(w,&ws_listener,e);}
static void manager_done(void*d,struct ext_workspace_manager_v1*m){}
static const struct ext_workspace_manager_v1_listener manager_listener={.workspace_group=manager_group,.workspace=manager_workspace,.done=manager_done,.finished=manager_done};
static void global(void*d,struct wl_registry*r,uint32_t name,const char*interface,uint32_t version){
 if(!strcmp(interface,"wl_shm"))shm=wl_registry_bind(r,name,&wl_shm_interface,1);
 else if(!strcmp(interface,"ext_workspace_manager_v1")){workspaces=wl_registry_bind(r,name,&ext_workspace_manager_v1_interface,1);ext_workspace_manager_v1_add_listener(workspaces,&manager_listener,NULL);}
 else if(!strcmp(interface,"ext_image_copy_capture_manager_v1"))copies=wl_registry_bind(r,name,&ext_image_copy_capture_manager_v1_interface,1);
 else if(!strcmp(interface,"hyprland_workspace_image_capture_source_manager_v1"))sources=wl_registry_bind(r,name,&hyprland_workspace_image_capture_source_manager_v1_interface,1);
}
static void global_removed(void*d,struct wl_registry*r,uint32_t name){}
static const struct wl_registry_listener registry_listener={global,global_removed};
static void buffer_size(void*d,struct ext_image_copy_capture_session_v1*s,uint32_t w,uint32_t h){width=w;height=h;}
static void shm_format(void*d,struct ext_image_copy_capture_session_v1*s,uint32_t f){if(f==WL_SHM_FORMAT_ARGB8888||f==WL_SHM_FORMAT_XRGB8888){format=f;have_format=1;}}
static void dmabuf_device(void*d,struct ext_image_copy_capture_session_v1*s,struct wl_array*a){}
static void dmabuf_format(void*d,struct ext_image_copy_capture_session_v1*s,uint32_t f,struct wl_array*a){}
static void session_done(void*d,struct ext_image_copy_capture_session_v1*s){configured=1;}
static void session_stopped(void*d,struct ext_image_copy_capture_session_v1*s){finished=1;}
static const struct ext_image_copy_capture_session_v1_listener session_listener={.buffer_size=buffer_size,.shm_format=shm_format,.dmabuf_device=dmabuf_device,.dmabuf_format=dmabuf_format,.done=session_done,.stopped=session_stopped};
static void frame_transform(void*d,struct ext_image_copy_capture_frame_v1*f,uint32_t t){transform=t;}
static void frame_damage(void*d,struct ext_image_copy_capture_frame_v1*f,int32_t x,int32_t y,int32_t w,int32_t h){}
static void frame_time(void*d,struct ext_image_copy_capture_frame_v1*f,uint32_t a,uint32_t b,uint32_t c){}
static void frame_ready(void*d,struct ext_image_copy_capture_frame_v1*f){success=1;finished=1;}
static void frame_failed(void*d,struct ext_image_copy_capture_frame_v1*f,uint32_t reason){fprintf(stderr,"Capture failed: %u\n",reason);finished=1;}
static const struct ext_image_copy_capture_frame_v1_listener frame_listener={.transform=frame_transform,.damage=frame_damage,.presentation_time=frame_time,.ready=frame_ready,.failed=frame_failed};
static long millis(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000+t.tv_nsec/1000000;}
static int wait_flag(int*flag,int timeout){long until=millis()+timeout;while(!*flag&&millis()<until){while(wl_display_prepare_read(display)!=0){if(wl_display_dispatch_pending(display)<0)return 0;}wl_display_flush(display);struct pollfd fd={.fd=wl_display_get_fd(display),.events=POLLIN};int result=poll(&fd,1,100);if(result>0&&(fd.revents&POLLIN)){if(wl_display_read_events(display)<0)return 0;}else wl_display_cancel_read(display);if(wl_display_dispatch_pending(display)<0)return 0;}return *flag;}
int main(int argc,char**argv){
 if(argc!=2){fprintf(stderr,"Usage: workspace-capture workspace-name\n");return 2;}display=wl_display_connect(NULL);if(!display)return 3;struct wl_registry*registry=wl_display_get_registry(display);wl_registry_add_listener(registry,&registry_listener,NULL);if(wl_display_roundtrip(display)<0||wl_display_roundtrip(display)<0)return 4;if(!shm||!workspaces||!copies||!sources){fprintf(stderr,"Workspace capture protocol unavailable\n");return 5;}
 struct workspace*selected=NULL;for(int i=0;i<count;i++)if(!entries[i].removed&&entries[i].name&&!strcmp(entries[i].name,argv[1])){selected=&entries[i];break;}if(!selected){fprintf(stderr,"Workspace no longer exists\n");return 6;}
 struct ext_image_capture_source_v1*source=hyprland_workspace_image_capture_source_manager_v1_create_source(sources,selected->handle,1);struct ext_image_copy_capture_session_v1*session=ext_image_copy_capture_manager_v1_create_session(copies,source,0);ext_image_copy_capture_session_v1_add_listener(session,&session_listener,NULL);if(!wait_flag(&configured,1200)||!have_format||!width||!height||(uint64_t)width*height>64000000)return 7;
 size_t size=(size_t)width*height*4;int fd=memfd_create("tablet-workspace",MFD_CLOEXEC);if(fd<0||ftruncate(fd,size)<0)return 8;uint8_t*data=mmap(NULL,size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);if(data==MAP_FAILED)return 8;struct wl_shm_pool*pool=wl_shm_create_pool(shm,fd,size);struct wl_buffer*buffer=wl_shm_pool_create_buffer(pool,0,width,height,width*4,format);wl_shm_pool_destroy(pool);close(fd);
 struct ext_image_copy_capture_frame_v1*frame=ext_image_copy_capture_session_v1_create_frame(session);ext_image_copy_capture_frame_v1_add_listener(frame,&frame_listener,NULL);ext_image_copy_capture_frame_v1_attach_buffer(frame,buffer);ext_image_copy_capture_frame_v1_damage_buffer(frame,0,0,width,height);ext_image_copy_capture_frame_v1_capture(frame);if(!wait_flag(&finished,1600)||!success)return 9;
 printf("P6\n# transform %u\n%u %u\n255\n",transform,width,height);uint8_t*row=malloc((size_t)width*3);if(!row)return 10;for(uint32_t y=0;y<height;y++){for(uint32_t x=0;x<width;x++){size_t src=((size_t)y*width+x)*4;row[x*3]=data[src+2];row[x*3+1]=data[src+1];row[x*3+2]=data[src];}if(fwrite(row,3,width,stdout)!=width)return 10;}free(row);munmap(data,size);wl_display_disconnect(display);return 0;
}
