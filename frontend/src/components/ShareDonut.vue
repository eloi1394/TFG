<script setup>
import { computed } from 'vue'
import { donutArcs } from '@/plan'

// The agreed split as a donut (sketch 5), drawn as SVG: no chart library (decision 2026-12-08). The legend says
// each share in words, so the colours are never the only way to read it (NF4).
// shares: [{ key, label, pct, color: { solid, tint, fg } }]
const props = defineProps({
  shares: { type: Array, required: true },
  size: { type: Number, default: 132 },
  center: { type: String, default: '' },
})
const R = 50
const STROKE = 18
const arcs = computed(() => donutArcs(props.shares).filter((a) => a.end > a.start))

function point(deg) {
  const rad = ((deg - 90) * Math.PI) / 180
  return [60 + R * Math.cos(rad), 60 + R * Math.sin(rad)]
}
function path(a) {
  if (a.end - a.start >= 359.99) return `M 60 ${60 - R} A ${R} ${R} 0 1 1 59.99 ${60 - R}` // a whole circle
  const [x1, y1] = point(a.start)
  const [x2, y2] = point(a.end)
  return `M ${x1} ${y1} A ${R} ${R} 0 ${a.end - a.start > 180 ? 1 : 0} 1 ${x2} ${y2}`
}
const summary = computed(() => props.shares.map((s) => `${s.label} ${s.pct} %`).join(', '))
</script>

<template>
  <div class="donut d-flex align-center flex-wrap ga-4">
    <svg :width="size" :height="size" viewBox="0 0 120 120" role="img" :aria-label="`Agreed split: ${summary}`">
      <circle cx="60" cy="60" :r="R" fill="none" stroke="#e3e0f7" :stroke-width="STROKE" />
      <path v-for="a in arcs" :key="a.key" :d="path(a)" fill="none" :stroke="a.color.solid" :stroke-width="STROKE"
            data-testid="donut-arc" />
      <!-- thin white gaps between the members, so neighbouring colours stay apart -->
      <line v-for="a in arcs.length > 1 ? arcs : []" :key="`gap-${a.key}`" x1="60" :y1="60 - R - STROKE / 2 - 1"
            x2="60" :y2="60 - R + STROKE / 2 + 1" stroke="#fff" stroke-width="2"
            :transform="`rotate(${a.start} 60 60)`" />
      <text v-if="center" x="60" y="65" text-anchor="middle" class="donut-center">{{ center }}</text>
    </svg>
    <ul class="donut-legend" aria-hidden="true">
      <li v-for="s in shares" :key="s.key" class="d-flex align-center ga-2">
        <span class="swatch" :style="{ background: s.color.solid }" />
        <span class="font-weight-medium">{{ s.label }}</span>
        <span class="text-secondary">{{ s.pct }} %</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.donut-legend {
  list-style: none;
  padding: 0;
  display: grid;
  gap: 6px;
}
.swatch {
  width: 12px;
  height: 12px;
  border-radius: 4px;
  flex-shrink: 0;
}
.donut-center {
  font-size: 15px;
  font-weight: 700;
  fill: #1f1c4d;
}
</style>
