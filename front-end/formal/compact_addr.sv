module compact_addr_formal;
    `include "r4_a_pack.svh"
    (* anyconst *) logic [3:0] rows;
    (* anyconst *) logic [15:0] depth;
    (* anyconst *) logic second;
    (* anyconst *) logic [8:0] index;

    wire fits = a_strip_fits(rows, depth);
    wire [7:0] base = a_chunk_base(rows, fits, second);
    wire [9:0] word_addr = operand_word(base, index);
    wire [31:0] bytes_total = 32'(rows) * 32'(depth);
    wire [31:0] first_words = (rows * (depth > 64 ? 32'd64 : 32'(depth)) + 3) >> 2;
    wire [31:0] second_words = depth > 64 ? (rows * (32'(depth) - 64) + 3) >> 2 : 0;

    always @* begin
        assume(rows >= 1 && rows <= 8 && depth >= 1 && depth <= 128);
        assert(fits == (bytes_total <= 512));
        if (!fits || !second) assert(base == 0);
        if (fits && depth > 64) begin
            assert(first_words + second_words <= 128);
            if (second) assert(base == first_words);
        end
        if (fits && index < (second ? second_words : first_words)) begin
            assert(word_addr < 128);
            if (second) assert(word_addr == first_words + index && word_addr >= first_words);
            else assert(word_addr == index && word_addr < first_words);
        end
        cover(rows == 7 && depth == 73 && second && fits && word_addr == 127 && index < second_words);
        cover(rows == 7 && depth == 74 && !fits && second && base == 0);
    end
endmodule
