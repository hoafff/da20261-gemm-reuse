#include <stdint.h>
#include <assert.h>
#include <stdio.h>
static int32_t mulh(int32_t a,int32_t b) {
 const int64_t x=(int64_t)a*b, d=INT64_C(1)<<32;
 return (int32_t)(x/d-(x<0 && x%d!=0));
}
static int32_t signed_ref_y(int32_t v,int32_t m,int32_t s) {
 const int64_t product=(int64_t)v*m;
 const int64_t round=(product+(INT64_C(1)<<30))/(INT64_C(1)<<31);
 return (int32_t)((round+(INT64_C(1)<<(s-1)))/(INT64_C(1)<<s));
}
static int32_t clip(int32_t y){return (y>255?255:y)-128;}
static int32_t candidate_y(int32_t v, const int32_t *p, unsigned j) {
   uint32_t t=(uint32_t)mulh((int32_t)((uint32_t)v<<2),p[16+j]);
   unsigned sh=(unsigned)(-p[32+j]);unsigned y=(t+1u+(1u<<sh))>>(sh+1u);
   return (int32_t)y;
}
static int32_t omit_one(int32_t v, const int32_t *p, unsigned j) {
   uint32_t t=(uint32_t)mulh((int32_t)((uint32_t)v<<2),p[16+j]);
   unsigned sh=(unsigned)(-p[32+j]);unsigned y=(t+(1u<<sh))>>(sh+1u);
   if(y>255)y=255;
   return (int32_t)y-128;
}
int main(void){
 const int32_t p[48]={[16+9]=1464338136,[32+9]=-9,[16+15]=1164674270,[32+15]=-7};
 assert(clip(signed_ref_y(6382,p[25],9))==-119);
 assert(clip(candidate_y(6382,p,9))==-119 && omit_one(6382,p,9)==-120);
 const int32_t z[]={59828,59829,60064,60065,60300,60301,159619};
 const int32_t out[]={253,254,254,255,255,256,676};
 for(unsigned i=0;i<sizeof(z)/sizeof(z[0]);i++){
  int32_t a=signed_ref_y(z[i],p[31],7), b=candidate_y(z[i],p,15);
  assert(a==b && a==out[i] && clip(a)==clip(b));
 }
 puts("PASS +1 witness (-119 vs -120); seven channel-15 clip/adjacent witnesses");
}