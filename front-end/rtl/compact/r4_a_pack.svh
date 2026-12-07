// Include inside both reader and core. Admission limits are 1..8 rows and
// 1..128 signed bytes per row. The second TK64 chunk starts on a word boundary.
function automatic logic a_strip_fits(input logic [3:0] rows, input logic [15:0] depth);
    case (rows)
        4'd1, 4'd2, 4'd3, 4'd4: a_strip_fits = depth <= 16'd128;
        4'd5: a_strip_fits = depth <= 16'd102;  // floor(512 / 5)
        4'd6: a_strip_fits = depth <= 16'd85;
        4'd7: a_strip_fits = depth <= 16'd73;
        4'd8: a_strip_fits = depth <= 16'd64;
        default: a_strip_fits = 1'b0;
    endcase
endfunction

function automatic logic [7:0] a_chunk_base(input logic [3:0] rows,
                                             input logic packed_strip, second_chunk);
    a_chunk_base = packed_strip && second_chunk ? {rows,4'b0000} : 8'd0;
endfunction

// Keep the carry for the address fault check before narrowing to seven bits.
function automatic logic [9:0] operand_word(input logic [7:0] base_word,
                                             input logic [8:0] local_word);
    operand_word = {2'b0,base_word} + {1'b0,local_word};
endfunction
