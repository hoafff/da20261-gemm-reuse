#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
static int32_t mulh(int32_t a,int32_t b) {
  const int64_t prod=(int64_t)a*(int64_t)b, den=INT64_C(1)<<32;
  return (int32_t)(prod/den-(prod<0 && prod%den!=0));
}
static int32_t f(int32_t v, const int32_t *p,unsigned j) {
   uint32_t t=(uint32_t)mulh((int32_t)((uint32_t)v<<2),p[16+j]);
   unsigned sh=(unsigned)(-p[32+j]);unsigned y=(t+1u+(1u<<sh))>>(sh+1u);
   if(y>255)y=255;
   return (int32_t)y-128;
}
static int32_t g(int32_t v, const int32_t *p,unsigned j) {
   uint32_t t=(uint32_t)mulh((int32_t)((uint32_t)v<<2),p[16+j]);
   unsigned sh=(unsigned)(-p[32+j]);unsigned y=(t+(1u<<sh))>>(sh+1u);
   if(y>255)y=255;
   return (int32_t)y-128;
}
int main(void) {
   const int32_t v=6382,m=1464338136,sh=9; const int32_t p[48]={[16+9]=m,[32+9]=-sh};
   const int64_t prod=(int64_t)v*m;
   const int64_t r=(prod+(INT64_C(1)<<30))/(INT64_C(1)<<31);
   const int64_t expected=(r+(INT64_C(1)<<(sh-1)))/(INT64_C(1)<<sh)-128;
   const int32_t got=f(v,p,9), bad=g(v,p,9);
   assert(expected==-119 && got==expected && bad==-120 && got!=bad);
   printf("v=%" PRId32 " M=%" PRId32 " sh=%" PRId32 " expected=%" PRId64 " candidate=%" PRId32 " no-plus-one=%" PRId32 "\n",v,m,sh,expected,got,bad);
}