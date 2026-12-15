#include <array>
#include <fstream>
#include <stdexcept>
#include <string>
#include "tensorflow/lite/kernels/internal/reference/integer_ops/conv.h"
#include "tensorflow/lite/kernels/internal/quantization_util.h"
template<typename T,int N> std::array<T,N> read(const std::string &name){
 std::ifstream f(name,std::ios::binary);std::array<T,N> a{};
 if(!f.read(reinterpret_cast<char*>(a.data()),N*sizeof(T))||f.peek()!=EOF)throw std::runtime_error(name);
 return a;
}
int main(){
 using namespace tflite;
 const auto w=read<int8_t,432>("work/weights.ohwi"); const auto bias=read<int32_t,16>("work/bias.i32");
 std::ifstream fp("work/scales.txt"); double si,so,sw;fp>>si>>so;
 int32_t q[32]={};for(int i=0;i<16;i++){if(!(fp>>sw))return 2;QuantizeMultiplier(si*sw/so,q+i,q+16+i);}
 std::ofstream("work/upstream.i32",std::ios::binary).write(reinterpret_cast<char*>(q),sizeof q);
 ConvParams p={};p.input_offset=128;p.output_offset=-128;p.weights_offset=0;
 p.stride_height=p.stride_width=p.dilation_height_factor=p.dilation_width_factor=1;
 p.padding_values.height=p.padding_values.width=1;p.quantized_activation_min=-128;p.quantized_activation_max=127;
 for(const std::string s:{"chelsea","coffee"}){
  const auto x=read<int8_t,3072>("work/"+s+"-input.i8");int8_t y[16384]={};
  reference_integer_ops::ConvPerChannel(p,q,q+16,RuntimeShape({1,32,32,3}),x.data(),RuntimeShape({16,3,3,3}),w.data(),
     RuntimeShape({16}),bias.data(),RuntimeShape({1,32,32,16}),y);
  std::ofstream("work/"+s+"-cpp.i8",std::ios::binary).write(reinterpret_cast<char*>(y),sizeof y);
 }
}
