#define _GNU_SOURCE
#include <arpa/inet.h>
#include <netdb.h>
#include <openssl/ssl.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/select.h>
#include <unistd.h>
#include <errno.h>
#include <time.h>

#define REQUIRE(x) do { if(!(x)){perror(#x); exit(1);} }while(0)
#define LIMIT 1048576
static int endpoint(int port,int udp,int server){
    int f=socket(AF_INET,udp?SOCK_DGRAM:SOCK_STREAM,0),one=1;
    REQUIRE(f>=0);
    struct sockaddr_in a={.sin_family=AF_INET,.sin_port=htons(port)};
    if(!server) inet_pton(AF_INET,"198.18.0.2",&a.sin_addr);
    setsockopt(f,SOL_SOCKET,SO_REUSEADDR,&one,sizeof one);
    struct timeval tv={8,0};
    setsockopt(f,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv);
    setsockopt(f,SOL_SOCKET,SO_SNDTIMEO,&tv,sizeof tv);
    if(server){
        REQUIRE(!bind(f,(void*)&a,sizeof a));
        if(!udp) REQUIRE(!listen(f,128));
    }else REQUIRE(!connect(f,(void*)&a,sizeof a));
    return f;
}
// One network-order length and one body per connection. Suspend reads during echo.
struct stream { unsigned char *buf; size_t pos,end; int writing; time_t last; };
static struct stream clients[256];
static void release(int fd){
    free(clients[fd].buf);
    clients[fd]=(struct stream){0};
    close(fd);
}
static void serve(void){
    int listener=endpoint(9000,0,1),ep=epoll_create1(0);
    struct epoll_event ev={.events=EPOLLIN,.data.fd=listener},events[64];
    REQUIRE(!epoll_ctl(ep,EPOLL_CTL_ADD,listener,&ev));
    for(;;){
        int count=epoll_wait(ep,events,64,500);
        for(int i=0;i<count;i++){
            int f=events[i].data.fd;
            if(f==listener){
                f=accept4(listener,NULL,NULL,SOCK_NONBLOCK);
                if(f<0) continue;
                if(f>=256){close(f);continue;}
                clients[f]=(struct stream){malloc(4),0,4,0,time(NULL)};
                ev.data.fd=f; ev.events=EPOLLIN;
                if(!clients[f].buf||epoll_ctl(ep,EPOLL_CTL_ADD,f,&ev)) release(f);
                continue;
            }
            struct stream *s=&clients[f];
            unsigned char *p=s->buf+s->pos;
            ssize_t n=s->writing?write(f,p,s->end-s->pos):read(f,p,s->end-s->pos);
            if(n<0 && (errno==EAGAIN||errno==EINTR)) continue;
            if(n<=0){release(f);continue;}
            s->last=time(NULL);
            s->pos+=n;
            if(s->pos<s->end) continue;
            if(s->writing){release(f);continue;}
            if(s->end==4){
                uint32_t len;
                memcpy(&len,s->buf,4);len=ntohl(len);
                if(!len||len>LIMIT){release(f);continue;}
                s->end+=len;
                void *larger=realloc(s->buf,s->end);
                if(!larger){release(f);continue;}
                s->buf=larger;
            }else{
                s->writing=1;s->pos=0;
                ev.events=EPOLLOUT;ev.data.fd=f;
                if(epoll_ctl(ep,EPOLL_CTL_MOD,f,&ev)) release(f);
            }
        }
        for(int j=0;j<256;j++)
            if(clients[j].buf && time(NULL)-clients[j].last>12) release(j);
    }
}
static void exact(int f,void *buf,size_t size,int sendit){
    unsigned char *b=buf;
    while(size){
        struct pollfd p={f,sendit?POLLOUT:POLLIN,0};
        REQUIRE(poll(&p,1,10000)>0);
        ssize_t n=sendit?write(f,b,size):read(f,b,size);
        REQUIRE(n>0); size-=n;b+=n;
    }
}
static void file_test(void){
    int f=endpoint(9000,0,0);
    unsigned char *b=malloc(LIMIT);
    REQUIRE(b);
    FILE *in=fopen("/run/input.bin","rb");
    REQUIRE(in && fread(b,1,LIMIT,in)==LIMIT);
    uint32_t len=htonl(LIMIT);
    exact(f,&len,4,1);exact(f,b,LIMIT,1);
    exact(f,&len,4,0);REQUIRE(ntohl(len)==LIMIT);
    exact(f,b,LIMIT,0);
    FILE *out=fopen("/run/output.bin","wb");
    REQUIRE(out && fwrite(b,1,LIMIT,out)==LIMIT && !fclose(out));
    puts("1048576 bytes sent and returned");
    free(b);
}
static void datagram(int server){
    int f=endpoint(9001,1,server);
    char b[2048];
    if(server) for(;;){
        struct sockaddr_in from;socklen_t l=sizeof from;
        ssize_t n=recvfrom(f,b,sizeof b,0,(void*)&from,&l);
        if(n>0) sendto(f,b,n,0,(void*)&from,l);
    }
    REQUIRE(write(f,"probe",5)==5);
    fd_set r;FD_ZERO(&r);FD_SET(f,&r);
    struct timeval t={2,0};
    REQUIRE(select(f+1,&r,NULL,NULL,&t)>0);
    REQUIRE(read(f,b,sizeof b)==5 && !memcmp(b,"probe",5));
    puts("UDP echo verified");
}
static void http(int tls){
    int listener=endpoint(tls?8443:8081,0,1);
    SSL_CTX *ctx=NULL;
    if(tls){
        ctx=SSL_CTX_new(TLS_server_method());
        REQUIRE(ctx && SSL_CTX_use_certificate_file(ctx,"/run/cert.pem",SSL_FILETYPE_PEM)==1);
        REQUIRE(SSL_CTX_use_PrivateKey_file(ctx,"/run/key.pem",SSL_FILETYPE_PEM)==1);
    }
    const char reply[]="HTTP/1.1 200 OK\r\nContent-Length: 8\r\nConnection: close\r\n\r\nNetGuard";
    for(;;){
        int f=accept(listener,NULL,NULL);
        if(f<0)continue;
        SSL *s=NULL;
        if(tls){
            s=SSL_new(ctx);SSL_set_fd(s,f);
            if(SSL_accept(s)!=1){SSL_free(s);close(f);continue;}
        }
        char buf[4096]={0};int used=0;
        while(used<4095){
            int n=tls?SSL_read(s,buf+used,4095-used):recv(f,buf+used,4095-used,0);
            if(n<=0)break;
            used+=n;
            if(strstr(buf,"\r\n\r\n")){
                if(!strncmp(buf,"GET ",4)){
                    if(tls) SSL_write(s,reply,sizeof reply-1);
                    else send(f,reply,sizeof reply-1,0);
                }
                break;
            }
        }
        if(s){SSL_shutdown(s);SSL_free(s);}close(f);
    }
}
static void resolve(void){
    struct addrinfo *result,hints={.ai_family=AF_INET,.ai_socktype=SOCK_STREAM};
    int rc=getaddrinfo("app.campus.test",NULL,&hints,&result);
    if(rc){fprintf(stderr,"%s\n",gai_strerror(rc));exit(1);}
    puts(inet_ntoa(((struct sockaddr_in*)result->ai_addr)->sin_addr));
    freeaddrinfo(result);
}
int main(int argc,char **argv){
    signal(SIGPIPE,SIG_IGN);
    if(argc!=2)return 2;
    char *mode=argv[1];
    if(!strcmp(mode,"serve"))serve();
    else if(!strcmp(mode,"file"))file_test();
    else if(!strcmp(mode,"udpserve"))datagram(1);
    else if(!strcmp(mode,"udp"))datagram(0);
    else if(!strcmp(mode,"dns"))resolve();
    else if(!strcmp(mode,"http"))http(0);
    else if(!strcmp(mode,"tls"))http(1);
    else return 2;
    return 0;
}
