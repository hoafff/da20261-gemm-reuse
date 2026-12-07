# OpenDB keys libraries by basename. The 9T .tlef owns CoreSite and has
# the same stem as the cell LEF. Both must be loaded as libraries.
set stems {}
foreach lef $::env(LEFS) {
    set stem [file rootname [file tail $lef]]
    if {$stem in $stems} {
        set handle [file tempfile temporary]
        close $handle
        set directory "${temporary}.views"
        try {
            file mkdir $directory
            set alias [file join $directory "view[llength $stems]_${stem}.lef"]
            file link -symbolic $alias [file normalize $lef]
            read_lef $alias
        } finally {
            file delete -force $directory
            file delete $temporary
        }
    } else {
        read_lef $lef
    }
    lappend stems $stem
}
