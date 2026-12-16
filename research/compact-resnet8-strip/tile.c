/* Genuine Chelsea Conv0 y=15..16, x=8..23. Same ELF in all four arms. */
#include <da20261.h>
enum {X=0x1000,A=0x1c00,C=0x2000,W=0x2800,T=0x3000,P=0x3400,Q=0x3800};
#define NOINLINE __attribute__((noinline))
/* Only a NOP executes at each named observer point; never inject P0 traffic. */
#define MARK(name) __asm__ volatile(".globl strip_" #name "\nstrip_" #name ":\n\tnop" ::: "memory")

static inline int32_t dot4(uint32_t a,uint32_t b){
 int32_t r;__asm__(".insn r 0x33,4,4,%0,%1,%2":"=r"(r):"r"(a),"r"(b));return r;
}
static inline int32_t mulh(int32_t a,int32_t b){
 int32_t r;__asm__(".insn r 0x33,1,1,%0,%1,%2":"=r"(r):"r"(a),"r"(b));return r;
}
NOINLINE static void im2col8(unsigned stripe, uint8_t *a){
 const uint8_t *x=(const uint8_t *)(X+3*((14+(stripe>>1))*32+7+(stripe&1)*8));
 for(unsigned i=0;i<8;i++,x+=3){
   for(unsigned r=0;r<3;r++)for(unsigned t=0;t<9;t++)*a++=x[96*r+t];
   *a++=0;
 }
}
NOINLINE static void cpu8(const uint32_t *a,int32_t *c){
 for(unsigned i=0;i<8;i+=2,a+=14,c+=32){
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
NOINLINE static void quantize8(const volatile int32_t *c,volatile int8_t *q){
 const int32_t *p=(const int32_t*)P;
 for(unsigned i=0;i<128;i++){
   unsigned j=i&15;int32_t v=c[i]+p[j];if(v<0)v=0;
   unsigned hi=(uint32_t)mulh(v,p[16+j]),lo=(uint32_t)mul_i32(v,p[16+j]);
   unsigned r=(hi<<1)+(lo>>31)+((lo>>30)&1);
   unsigned sh=(unsigned)(-p[32+j]);unsigned y=(r+(1u<<(sh-1)))>>sh;
   if(y>255)y=255;
   q[i]=(int8_t)((int)y-128);
 }
}
NOINLINE static unsigned consume8(const volatile uint8_t *q,unsigned h){
 for(unsigned i=0;i<128;i++)h=(h<<5)+h+q[i];
 return h;
}
int main(void){
 const unsigned mode=mailbox.mode;
 if(mode>3)return 10;
 const unsigned halves=1+(mode>>1);
 static const struct gemm_job desc[2]={{8,16,28,A,W,C,8192},{16,16,28,A,W,C,8192}};
 unsigned hash=0;
 MARK(begin);
 for(unsigned g=0;g<4;g+=halves){
   MARK(pack);
   for(unsigned s=0;s<halves;s++)im2col8(g+s,(uint8_t *)(A+s*224));
   MARK(compute);
   if(mode&1){
     for(unsigned s=0;s<halves;s++)cpu8((const uint32_t *)(A+s*224),(int32_t *)(C+s*512));
   }else{
     int rc=(int)gemm_run(&desc[halves-1],DA20261_POLL);
     if(rc)return rc;
   }
   MARK(post);
   for(unsigned s=0;s<halves;s++)quantize8((const volatile int32_t *)(C+s*512),(volatile int8_t *)(Q+(g+s)*128));
   MARK(consume);
   for(unsigned s=0;s<halves;s++)hash=consume8((const volatile uint8_t *)(Q+(g+s)*128),hash);
   MARK(commit);
 }
 da20261_put_i32((int32_t)hash);
 MARK(end);
 return 0;
}
