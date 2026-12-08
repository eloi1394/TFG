<script setup>
import { computed } from 'vue'

// A ring filled to `value` % (0–100), drawn in SVG (no chart library: decision 2026-12-08). The ring is one
// image for screen readers, described by `label`; the default slot replaces the % in the middle.
const props = defineProps({
  value: { type: Number, required: true },
  label: { type: String, required: true },
  size: { type: Number, default: 96 },
  thickness: { type: Number, default: 10 },
  color: { type: String, default: 'rgb(var(--v-theme-primary))' },
  track: { type: String, default: '#E3E0F7' },
})

const clamped = computed(() => Math.min(100, Math.max(0, Number.isFinite(props.value) ? props.value : 0)))
const r = computed(() => (props.size - props.thickness) / 2)
const circumference = computed(() => 2 * Math.PI * r.value)
const dash = computed(() => `${(clamped.value / 100) * circumference.value} ${circumference.value}`)
</script>

<template>
  <div class="progress-ring" :style="{ width: `${size}px`, height: `${size}px` }" role="img" :aria-label="label">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
      <circle :cx="size / 2" :cy="size / 2" :r="r" fill="none" :stroke="track" :stroke-width="thickness" />
      <circle :cx="size / 2" :cy="size / 2" :r="r" fill="none" :stroke="color" :stroke-width="thickness"
              stroke-linecap="round" :stroke-dasharray="dash" :transform="`rotate(-90 ${size / 2} ${size / 2})`"
              data-testid="ring-fill" />
    </svg>
    <span class="progress-ring-center" aria-hidden="true">
      <slot>{{ Math.round(clamped) }}%</slot>
    </span>
  </div>
</template>

<style scoped>
.progress-ring {
  position: relative;
  flex-shrink: 0;
}
.progress-ring-center {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
  font-size: 1.25rem;
  font-weight: 700;
}
</style>
