module rawq_u #(
 parameter SERIAL=1
) (
 input logic clk,rst,kill,
 input logic start_valid, input logic [7:0] start_epoch,
 output logic start_ready,
 input logic in_valid, input logic [7:0] in_epoch,
 input logic [5:0] in_word, input logic [1:0] in_lane,
 input logic signed [31:0] in_c,in_corr,in_m,in_shift,
 output logic in_ready,
 output logic out_valid, input logic out_ready,
 output logic [7:0] out_epoch, output logic [5:0] out_word,
 output logic [31:0] out_data, output logic [3:0] out_keep,
 output logic out_last,out_commit,out_done,
 output logic active,busy,fault_event,faulted,killed
);
 logic seen_epoch,full;
 logic [7:0] epoch_q;
 logic [5:0] word_q;
 logic [1:0] lane_q;
 logic [23:0] partial;
 logic [17:0] xrem;
 logic [48:0] addend,acc;
 logic [4:0] remain;
 logic [3:0] sh_q;
 wire signed [32:0] z = $signed({in_c[31],in_c})+$signed({in_corr[31],in_corr});
 wire signed [32:0] s_mag = -$signed({in_shift[31],in_shift});
 wire [17:0] v = z<0 ? 18'd0 : z[17:0];
 wire meta_ok = (in_m>0 && in_shift<=-32'sd7 && in_shift>=-32'sd11);
 wire tuple_ok = (z<=33'sd206542 && meta_ok);
 wire tags_ok = in_epoch==epoch_q && in_word==word_q && in_lane==lane_q;
 wire [48:0] sum_next = acc + (xrem[0] ? addend : 49'd0);
 wire [48:0] result_product;
 wire [3:0] result_shift;
 wire [7:0] q_byte;
 generate
  if (SERIAL) begin:g_s
    assign result_product=sum_next;
    assign result_shift=sh_q;
  end else begin:g_p
    assign result_product={31'd0,v}*{18'd0,in_m[30:0]};
    assign result_shift=s_mag[3:0];
  end
 endgenerate
 rawq_reduce reduction(.product(result_product),.sh(result_shift),.qb(q_byte));

 assign start_ready = !rst && !kill && !active && !full && !busy;
 assign in_ready = !rst && !kill && active && !full && !busy;
 assign out_valid = !rst && full;
 assign out_keep = out_valid ? 4'hf : 4'h0;
 assign out_last = out_valid && out_word==6'd63;
 assign out_commit = out_valid && out_ready && active && !kill && out_epoch==epoch_q;
 assign out_done = out_commit && out_last;
 wire start_fire=start_valid&&start_ready;
 wire in_fire=in_valid&&in_ready;
 wire drain=out_valid&&out_ready;

 task automatic place_byte(input logic [7:0] b);
  begin
   case(lane_q)
    2'd0: partial[7:0]<=b;
    2'd1: partial[15:8]<=b;
    2'd2: partial[23:16]<=b;
    2'd3: begin
      out_data<={b,partial};
      out_epoch<=epoch_q;
      out_word<=word_q;
      full<=1'b1;
    end
   endcase
   if (lane_q!=2'd3) lane_q<=lane_q+2'd1;
  end
 endtask

 always_ff @(posedge clk) begin
   if (rst) begin
    seen_epoch<=0;full<=0;epoch_q<=0;word_q<=0;lane_q<=0;partial<=0;
    xrem<=0;addend<=0;acc<=0;remain<=0;sh_q<=0;
    out_epoch<=0;out_word<=0;out_data<=0;
    active<=0;busy<=0;fault_event<=0;faulted<=0;killed<=0;
   end else begin
    fault_event<=0;
    if (drain) full<=0;
    if (kill) begin
     if(active) killed<=1;
     active<=0;busy<=0;partial<=0;lane_q<=0;xrem<=0;addend<=0;acc<=0;remain<=0;sh_q<=0;
     // Do not overwrite exposed full/tag/data while the sink stalls.
    end else if (start_fire) begin
     if (seen_epoch && start_epoch==epoch_q) begin
      fault_event<=1;faulted<=1;
     end else begin
      seen_epoch<=1;epoch_q<=start_epoch;active<=1;word_q<=0;lane_q<=0;
      partial<=0;faulted<=0;killed<=0;
     end
    end else if (out_commit) begin
     partial<=0;lane_q<=0;
     if(out_last) active<=0;
     else word_q<=word_q+6'd1;
    end else if (in_fire) begin
     if (!(tuple_ok && tags_ok)) begin
      fault_event<=1;faulted<=1;active<=0;partial<=0;lane_q<=0;
     end else if (SERIAL) begin
      busy<=1;xrem<=v;addend<={18'd0,in_m[30:0]};acc<=0;remain<=5'd18;sh_q<=s_mag[3:0];
     end else begin
      place_byte(q_byte);
     end
    end else if (busy) begin
     if (remain==5'd1) begin
      busy<=0;remain<=0;place_byte(q_byte);
     end else begin
      xrem<=xrem>>1;addend<=addend<<1;acc<=sum_next;remain<=remain-5'd1;
     end
    end
   end
 end
endmodule
