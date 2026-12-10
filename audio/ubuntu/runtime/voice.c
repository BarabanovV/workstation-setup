#include <ladspa.h>
#include <math.h>
#include <stdlib.h>
void *noise_new(void);
void noise_free(void *);
void noise_process(void *, const float *, float *, unsigned long, int);
typedef struct {
  void *cleaner;
  float *port[5], gate, comp, limit, ga, gr, ca, cr, lr;
} Voice;
static float coeff(float ms, unsigned long rate) {
  return -expm1f(-1000.f / (ms * rate));
}
static LADSPA_Handle create(const LADSPA_Descriptor *d, unsigned long rate) {
  Voice *v = calloc(1, sizeof *v);
  if (v) {
    v->cleaner = noise_new();
    v->ga = coeff(2, rate);
    v->gr = coeff(190, rate);
    v->ca = coeff(6, rate);
    v->cr = coeff(110, rate);
    v->lr = coeff(65, rate);
    v->limit = 1;
  }
  return v;
}
static void connect_port(LADSPA_Handle h, unsigned long p, float *buf) {
  ((Voice *)h)->port[p] = buf;
}
static float knee(float x, float width) {
  float y = x + width * .5f;
  return y <= 0 ? 0 : x >= width * .5f ? x : y * y / (2 * width);
}
static void run(LADSPA_Handle h, unsigned long count) {
  Voice *v = h;
  float gt = *v->port[2], ct = *v->port[3];
  for (unsigned long i = 0; i < count; i++) {
    float x = v->port[0][i], p = x * x;
    v->gate += (p - v->gate) * (p > v->gate ? v->ga : v->gr);
    float expansion = fminf(
        12.0412f, .65f * knee(gt - 10 * log10f(v->gate + 1e-20f), 12.0412f));
    x *= expf(-.115129255f * expansion);
    p = x * x;
    v->comp += (p - v->comp) * (p > v->comp ? v->ca : v->cr);
    float reduction =
        (1 - 1 / 3.1f) * knee(10 * log10f(v->comp + 1e-20f) - ct, 9.5424f);
    x *= expf(.115129255f * (7.f - reduction));
    v->limit = fminf(v->limit + (1 - v->limit) * v->lr,
                     .89125094f / fmaxf(.89125094f, fabsf(x)));
    v->port[1][i] = x * v->limit;
  }
  if (*v->port[4] > .5f && v->cleaner)
    noise_process(v->cleaner, v->port[1], v->port[1], count,
                  *v->port[4] < 1.5f);
}
static void destroy(LADSPA_Handle h) {
  Voice *v = h;
  noise_free(v->cleaner);
  free(v);
}
static const LADSPA_PortDescriptor ports[] = {9, 10, 5, 5, 5};
static const char *const names[] = {"In", "Out", "Gate dB", "Compressor dB",
                                    "Noise"};
static const LADSPA_PortRangeHint hints[] = {
    {0}, {0}, {3, -90, 0}, {3, -70, 0}, {3, 0, 2}};
static const LADSPA_Descriptor desc = {.UniqueID = 59872,
                                       .Label = "solo_voice",
                                       .Name = "SoloCast warm voice",
                                       .Maker = "Local",
                                       .Copyright = "MIT",
                                       .PortCount = 5,
                                       .PortDescriptors = ports,
                                       .PortNames = names,
                                       .PortRangeHints = hints,
                                       .instantiate = create,
                                       .connect_port = connect_port,
                                       .run = run,
                                       .cleanup = destroy};
const LADSPA_Descriptor *ladspa_descriptor(unsigned long n) {
  return n ? NULL : &desc;
}
