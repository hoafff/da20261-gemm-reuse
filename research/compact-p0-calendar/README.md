# Q1 · Same-resource scheduling go/no-go
Status: exact replay of archived nominal events + conditional offline CPU calendars.
R2 is documentation-only: model, model output and all comparison gates unchanged.
No RTL, synthesis, STA, board, protected case or Git change. This is not a
performance measurement or a universal bound.

## Scope and preregistration
Source: Compact TK64 A_ONLY=RETAIN_A=DMA_E1=1, four Dot4, D history overlap
af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f on original
508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb. Retain the existing 512-byte 1RW
operand SRAM, two operand slabs, 2-deep native input FIFO, 8-deep output
FIFO, one C writer slot, 4 KiB software reservation and 16 KiB total RAM.
No B residency, no partial C externalization, no padding/transposition,
no new pins or memory. Immutable row/column/chunk order within each command.
Exact menu: partition a fixed dense matrix into ordered, contiguous row
subdescriptors. B is the same payload and base. A advances by r*K and C by
4*r*N. Every subbase is 8 B aligned, rounded footprint fits, output row
intervals are disjoint, and each next descriptor follows prior C retirement,
completion and acknowledgment. No staging/copy cost for this menu. Customer
readback/postprocessing after the aggregate is not included in model cycles.

Choices frozen before computing comparative calendars:
- Fourier model-layer geometry M={7,8,12}, N=10, K=76, including tied-fit and
  no-fit cases. The [existing Fourier classifier](https://github.com/hoafff/da20261-gemm-reuse/blob/4ce60862bacfd78861b6569a286336e52f748bcd/research/compact-digits/README.md#L5-L18)
  uses 76 features and 10 centers. M=7/8/12 are synthetic descriptor batch
  choices for that geometry, not measured application batch frequencies or
  new dataset inference.
- KWS pointwise M=8,N=16,K=64 and final FC M=1,N=12,K=64. Exact public
  [MLPerf Tiny model](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/keyword_spotting/trained_models/kws_ref_model.tflite)
  uses 64→64 INT8 pointwise (logical M125,N64) and 12-way FC. A tile does not
  establish application accuracy or account for zero-point/bias/requant.
- Capacity counterexample (32,32,128): firmware [0,1000), A [1000,2000),
  B [2000,3000), C [3000,4000) in hex; no leftover scratch region presumed.
- Same synthetic CPU work in two calendars: 128 scratch loads, early release
  +250 or late +1450, next instruction eligible 4 idle edges after the actual
  response (cannot offer on the response edge). Physically eligible addresses
  may cycle among 64 aligned words at 0x3C00 for the five small geometry tests;
  this is an abstract workload and not a simulated MCU PC stream.
- Primary 48 edges per descriptor for CSR staging/START/polling evidence/ACK
  and firmware issue. Sensitivities 16/96, with 16 a deliberately optimistic
  undercharge if full STATUS/PENDING/PANELS plus ACK required. Scratch loads
  cannot be offered by that same CPU during the charged CSR interval; old
  CPU debt still retires before launch. The synthetic model lumps the entire
  assumed charge before each launch. It does not measure CSR sequencing,
  post-completion status/poll reads, ACK, or software scheduling in a real
  executable. Those costs may in reality fall before, after, or between
  modeled events; moving them can create or remove the observed phase ranking.
- Null one original descriptor. Strong static: exhaustive expected-calendar
  minimizer over all legal ordered partitions, one choice for both CPU phases,
  requiring all 128 requests retire, CPU finish no later than null in each
  phase and at most one consecutive eligible lost arbitration edge. Tie:
  fewer descriptors then lexical. Clairvoyant: same budget, CPU constraints,
  and exact menu, but select a partition separately with phase known. This
  selects an optimum only over the enumerated ordered partitions in this
  particular model. It is not a general upper bound on firmware or hardware
  schedules. The CPU gate compares the last retire and consecutive eligible
  lost grants for equal finite work, not each request's end-to-end latency,
  deadline, quantile (including p99), or service curve. Time before a
  scratch request can be offered is not eligible-grant stall. No thresholds or phases were tuned after seeing
  results. Compare two equal-weight synthetic phases; do not average them into
  a field incidence estimate.

## Precedence modeled
The reader has one cached P0 word and one packed beat, with byte and aligned
fast word paths, registered accepted debt, and EMIT lookahead only if credit.
Core issues one A SRAM request/edge, consumes previous response, never writes
A while reading it, consumes B only from prior FIFO occupancy, joins committed
A+B payloads, issues legal contexts, and retires before the next group/pack.
One physical P0 accept per edge with RR over eligible CPU and DMA, in which
CPU cannot replace its prior response, DMA E1 can replace a successful prior
response, and a denied offer remains reserved. Owner retirement is before the
new accept's liability, and C write offer has fixed original priority.
C writer can consume one output when slot/panel allow; its successful physical
write retire releases the slot, and the final panel word produces ACK. P0 owner
and credit are recomputed, not captured ready/grants slid along the timeline.

## Observed archive validation (not the plan estimates)
Independent geometry/event model matched all 9 D-on archival nominal physical
accept edges, kinds and addresses (5,301), all panel ACK edges and completion
edges. RAM image signed scalar sums separately verify archived accepted C data.
The raw ordinary warm project's no-reset D control logged 2,270 accepts and
matching next-edge responses, including firmware startup and readback; verified
owner and RR direction on the 153 DMA and 61 CPU eligible contention wins.
None of those captured readiness decisions are used as inputs to the alternate
calendars, and no new observed CPU behavior is asserted. Warm-reset scopes and
proof are separate from this nominal model.

## Model-only result and decision
- Fourier 12x10x76: null yields A/B/C words 380/532/120. Legal 6+6 yields
  228/532/120 because the original 8+4 row-strip count remains two, both new
  strips fit A; operand A writes similarly 380→228, A word reads 456 and
  Dot4 issues 570 unchanged. 4+8 yields no traffic reduction, even though it
  is a valid two-descriptor plan. With 48-edge charge, (6,6) early GEMM 3528
  vs null 3768 with CPU finish 1036 vs 1039. Late (6,6) GEMM 3527 vs null
  3769 but CPU finish **2264 vs 2213**; therefore that plan is inadmissible
  in the fixed matched-service comparison. Strongest single fair static plan
  is (12); the conditional oracle chooses (6,6) early and (12) late. Sum
  headroom is 240 model edges (190 at bill96; 272 at optimistic bill16).
  Relaxing late CPU finish to admit a 51-edge overrun at bill48 allows
  (6,6) as the strong static choice and removes this early/late policy gap.

  **The 240-edge conditional gap is not realizable by a causal P0-history-only
  selector in this model.** The first descriptor is an irrevocable (12)
  versus (6) choice and launches before either CPU release (+250/+1450) in
  all three billed cases (+16/+48/+96). Their observed histories up to that
  decision are identical. A causal chooser cannot know which future to use.
  An external, independently justified schedule hint, explicitly charged
  dispatch deferral, or a new legal mid-descriptor action would be a
  different problem. This comparison establishes none of them.
- Fourier 7/8 with K76: example legal 4+3 / 6+2 cuts reduce A by 133 / 152
  but add 266 B words. KWS 8x16x64 already retains A; cuts add B without
  saving A. KWS M1 permits no cut. The strongest static and conditional
  oracle coincide on all four other shapes and all charged-cost points.
- No hardware proposed. There is conditional synthetic headroom for a
  **firmware service/descriptor choice**, only on one shape and from a
  synthetic phase/gate. It fails the required effect in at least two independent
  workload families for a new contention-aware RTL/Q1 claim. Hold any firmware
  check until independent review of this model; if approved, use one fixed
  no-split vs static 6+6 matched comparison with actual APB and CPU costs first.
  Require same output/oracle and CPU service; abandon adaptation if strong
  static matches. Do not select new shapes or phases that happen to make the
  post-hoc model larger. A later discovery study may use a held-out operator
  inventory frozen from independently pinned workloads before any outcome,
  or a separate producer-bound mechanism sponsored by independent trace
  attribution (e.g. candidate faster reuse of bytes already in one cache word,
  no second port/word). Audit existing reader work and confirm this mechanism
  on genuinely different prospective workload families before choosing RTL.
  Don't market this as silicon, RTL, application speed, effect of predicting
  P0, or new tiling invention.

## Prior art and exclusion
[QUINN §3.2/4.3.1](https://www.mdpi.com/2073-431X/15/10/667) explicitly
compares operand-stationary styles which can spill partial C. The current
writer emits only final C and has fixed quota/ACK, so such spilling is not
a selectable V4 policy; extra partials/traffic would need new contract and
charging. Historical H4 already tests partial-A residency and this V4 spec
chooses full reload on overflow; it is not a V4 runtime policy. [DORY §4.2.3](https://arxiv.org/pdf/2008.07127#page=7) establishes static memory-aware tiling;
[MoCA §III](https://people.eecs.berkeley.edu/~ysshao/assets/papers/moca-hpca2023.pdf#page=3)
is prior art for dynamic memory pressure monitoring/throttling. Replacing
RR, splitting P0 credit, delaying a held offer, arbitrary byte packing,
foreknowledge-based selective idling, and storing nonfinal C are not the
mechanism evaluated. The result cannot rule out different valid substrate,
request generation or QoS policy.

## Replay
From the common scratch root:
  python3 -B compact-q1-calendar-v1/calendar.py \
    --overlap-archive compact-samegroup-ab-history-v1/integrated/overlap \
    --control-log compact-samegroup-warm-p0-v1/trials/D/control.log \
    --model-plans

The current model covers nominal arithmetic/credit geometry only and uses one
clock granularity. It does not model MCU instruction fetch, traps, pin boot,
warm reset, use of the SDK as a program, postprocessing, PPA, or all possible
legal traffic. P0 RR constraints remain unchanged throughout.
