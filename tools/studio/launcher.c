/* ELF entry point. Requires the isolated Studio .venv, never modifies game runtime. */
#define _GNU_SOURCE
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
int main(int argc,char **argv){
 char self[PATH_MAX],python[PATH_MAX],script[PATH_MAX];
 ssize_t n=readlink("/proc/self/exe",self,sizeof(self)-1);
 if(n<0||n>=(ssize_t)sizeof(self)-1){perror("/proc/self/exe");return 1;}self[n]=0;
 char *slash=strrchr(self,'/');if(!slash)return 1;*slash=0;
 if(snprintf(python,sizeof(python),"%s/.venv/bin/python",self)>=(int)sizeof(python)||snprintf(script,sizeof(script),"%s/studio.py",self)>=(int)sizeof(script))return 1;
 if(access(python,X_OK)!=0){fprintf(stderr,"Studio: execute bash instalar_dependencias.sh primeiro em %s\n",self);return 2;}
 char **args=calloc((size_t)argc+2,sizeof(char*));if(!args)return 1;
 args[0]=python;args[1]=script;for(int i=1;i<argc;i++)args[i+1]=argv[i];
 execv(python,args);perror("Studio");free(args);return 1;
}
