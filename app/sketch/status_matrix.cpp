// AFLA - state / fault indicator on the UNO Q 8x13 LED matrix.
//
// Enabled with AFLA_ENABLE_MATRIX (default on). Each state shows a simple
// pattern so the operator can read the machine from across the room:
//   Idle: single dot, running states: bar that grows with the phase,
//   Fault: full "X". The fault code is shown as a column count.
#include <Arduino.h>

#include "src/afla/types.h"

#ifndef AFLA_ENABLE_MATRIX
#define AFLA_ENABLE_MATRIX 1
#endif

#if AFLA_ENABLE_MATRIX
#include <Arduino_LED_Matrix.h>

namespace {
constexpr int kRows = 8;
constexpr int kCols = 13;
Arduino_LED_Matrix g_matrix;
bool g_matrix_ready = false;
uint8_t g_frame[kRows * kCols];

void clear() {
  for (auto& px : g_frame) px = 0;
}
void set(int r, int c) {
  if (r >= 0 && r < kRows && c >= 0 && c < kCols) g_frame[r * kCols + c] = 1;
}
}  // namespace

void aflaShowMatrix(afla::State state, afla::Fault fault) {
  if (!g_matrix_ready) {
    g_matrix.begin();
    g_matrix_ready = true;
  }
  clear();
  if (state == afla::State::Fault) {
    for (int i = 0; i < kRows; ++i) {
      set(i, i + 2);
      set(i, kCols - 3 - i);
    }
    for (int i = 0; i < static_cast<int>(fault); ++i) set(kRows - 1, i);
  } else {
    const int level = static_cast<int>(state);  // 0 (Idle) .. 7 (Returning)
    for (int c = 0; c <= level && c < kCols; ++c)
      for (int r = 3; r <= 4; ++r) set(r, c);
  }
  g_matrix.draw(g_frame);
}
#else
void aflaShowMatrix(afla::State, afla::Fault) {}
#endif
