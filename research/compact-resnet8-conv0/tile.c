/* Fixed R8 Conv0 slice, one runtime mode, one identical ELF. */
#include <da20261.h>
enum {X=0x1000,A=0x1c00,C=0x2000,W=0x2800,T=0x3000,P=0x3400,Q=0x3800};
static inline void mark(unsigned i){BARRIER();mailbox.marker=i;BARRIER();}
static inline int32_t dot4(uint32_t a,uint32_t b){
 int32_t r;__asm__(".insn r 0x33,4,4,%0,%1,%2":"=r"(r):"r"(a),"r"(b));return r;
}
static inline int32_t mulh(int32_t a,int32_t b){
 int32_t r;__asm__(".insn r 0x33,1,1,%0,%1,%2":"=r"(r):"r"(a),"r"(b));return r;
}
__attribute__((noinline)) static void im2col(void){
 const uint8_t *x=(const uint8_t*)(X+3*(14*32+7));uint8_t *a=(uint8_t*)A;
 for(unsigned i=0;i<16;i++,x+=3){
   for(unsigned r=0;r<3;r++)for(unsigned t=0;t<9;t++)*a++=x[96*r+t];
   *a++=0;
 }
}
__attribute__((noinline)) static void cpu(void){
 const uint32_t *a=(const uint32_t*)A; int32_t *c=(int32_t*)C;
 for(unsigned i=0;i<16;i+=2,a+=14,c+=32){
  const uint32_t *b=(const uint32_t*)T;
  for(unsigned j=0;j<16;j+=2,b+=14){
   int32_t s00=0,s01=0,s10=0,s11=0;
   for(unsigned k=0;k<7;k++){
    uint32_t x=a[k],y=a[7+k],u=b[k],v=b[7+k];
    s00+=dot4(x,u);s01+=dot4(x,v);s10+=dot4(y,u);s11+=dot4(y,v);
   }
   c[j]=s00;c[j+1]=s01;c[16+j]=s10;c[17+j]=s11;
  }
 }
}
__attribute__((noinline)) static void quantize(void){
 const volatile int32_t *c=(const volatile int32_t*)C;
 const int32_t *p=(const int32_t*)P;volatile int8_t *q=(volatile int8_t*)Q;
 for(unsigned i=0;i<256;i++){
   unsigned j=i&15;int32_t v=c[i]+p[j];if(v<0)v=0;
   unsigned hi=(uint32_t)mulh(v,p[16+j]),lo=(uint32_t)mul_i32(v,p[16+j]);
   unsigned r=(hi<<1)+(lo>>31)+((lo>>30)&1);
   unsigned sh=(unsigned)(-p[32+j]);unsigned y=(r+(1u<<(sh-1)))>>sh;
   if(y>255)y=255;
   q[i]=(int8_t)((int)y-128);
 }
 unsigned h=0;
 for(unsigned i=0;i<256;i++)h=(h<<5)+h+(uint8_t)q[i];
 da20261_put_i32((int32_t)h);
}
int main(void){
 unsigned mode=mailbox.mode;if(mode>1)return 10;
 mark(1);im2col();mark(2);
 if(mode)cpu();else{
  static const struct gemm_job desc={16,16,28,A,W,C,8192};
  int err=(int)gemm_run(&desc,DA20261_POLL);if(err)return err;
 }
 mark(3);quantize();mark(4);
 return 0;
}
