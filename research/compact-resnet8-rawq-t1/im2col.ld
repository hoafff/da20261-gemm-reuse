ENTRY(im2col8_coffee_top)
SECTIONS {
  . = 0x6a2;
  .text : { *(.text.im2col) }
  ASSERT(ADDR(.text)==0x6a2 && SIZEOF(.text)<=90, "im2col fit gate")
  /DISCARD/ : { *(.comment) *(.note*) }
}
