#include <math.h>
#include <rnnoise.h>
#include <stdlib.h>
typedef struct {
  DenoiseState *net;
  float input[480], dry[2][480], output[480];
  float speech;
  int pos, slot;
} Cleaner;
void *noise_new(void) {
  Cleaner *c = calloc(1, sizeof *c);
  if (c && !(c->net = rnnoise_create(NULL))) {
    free(c);
    return NULL;
  }
  return c;
}
void noise_free(void *h) {
  Cleaner *c = h;
  if (c) {
    rnnoise_destroy(c->net);
    free(c);
  }
}
void noise_process(void *h, const float *in, float *out, unsigned long n,
                   int gentle) {
  Cleaner *c = h;
  for (unsigned long i = 0; i < n; i++) {
    int p = c->pos;
    c->input[p] = in[i] * 32768.f;
    out[i] = c->output[p];
    if (++c->pos == 480) {
      float vad = rnnoise_process_frame(c->net, c->output, c->input);
      float start = c->speech;
      float target = fminf(1.f, fmaxf(0.f, (vad - .05f) / .65f));
      c->speech += (target - start) * (target > start ? .85f : .055f);
      float *dry = c->dry[c->slot];
      for (int k = 0; k < 480; k++) {
        float speech = start + (c->speech - start) * (k + 1) / 480.f;
        float wet = gentle ? .72f - .34f * speech : .72f;
        float mixed = (1 - wet) * dry[k] + wet * c->output[k];
        c->output[k] = fminf(.89125094f, fmaxf(-.89125094f, mixed / 32768.f));
        dry[k] = c->input[k];
      }
      c->slot ^= 1;
      c->pos = 0;
    }
  }
}
