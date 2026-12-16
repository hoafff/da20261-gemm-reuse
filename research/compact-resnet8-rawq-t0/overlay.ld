ENTRY(b_submit)
SECTIONS {
 . = 0x6fc;
 .entry : { *(.entry) }
 ASSERT(ADDR(.entry)==0x6fc && SIZEOF(.entry)<=0xa8, "entry exceeds unused CPU8 slot")
 . = 0x79c;
 .veneer : { *(.veneer) }
 ASSERT(ADDR(.veneer)==0x79c && SIZEOF(.veneer)==4, "trap trampoline out of fixed trampoline slot")
 . = 0x7a4;
 .quant : { *(.quant) }
 ASSERT(ADDR(.quant)==0x7a4 && SIZEOF(.quant)==2, "quant entry must be c.jr")
 . = 0x7a6;
 .body : { *(.body) *(.checks) }
 ASSERT(ADDR(.body)>=0x7a6 && .<=0x9c0, "body/table exceeds quant-only slot")
 /DISCARD/ : { *(.comment) *(.note*) }
}
