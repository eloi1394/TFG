<script setup>
import { computed } from 'vue'
import { pct } from '@/format'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'

// S6 fairness meter: each member's minutes and % of the week against the agreed band (share ± tolerance).
// Inside or outside the band is said in words and with an icon, not only with the colour (NF4).
const props = defineProps({ plan: { type: Object, required: true } })
const colorOf = useMemberColors()

const rows = computed(() => props.plan.members.map((m) => {
  const total = props.plan.total_min || 1
  const lo = (100 * m.band_min) / total
  const hi = (100 * m.band_max) / total
  const dev = m.band_deviation_min
  return {
    ...m,
    lo,
    hi,
    inside: dev === 0,
    note: dev === 0 ? 'inside the agreed range'
      : dev > 0 ? `${dev} min more than the agreed range` : `${-dev} min less than the agreed range`,
  }
}))
</script>

<template>
  <div>
    <div v-for="m in rows" :key="m.user_id" class="mb-4">
      <div class="d-flex flex-wrap align-baseline ga-2">
        <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="24" class="align-self-center" />
        <span class="font-weight-medium">{{ m.display_name }}</span>
        <span>{{ m.minutes }} min · {{ pct(m.pct) }}</span>
        <v-spacer />
        <span class="text-body-small text-secondary">
          agreed {{ m.share_pct }} % ± {{ plan.tolerance_pct }}: {{ m.band_min }}–{{ m.band_max }} min
        </span>
      </div>
      <div class="meter" role="img"
           :aria-label="`${m.display_name}: ${pct(m.pct)} of the week, agreed ${pct(m.lo)} to ${pct(m.hi)}, ${m.note}`">
        <div class="meter-band" :style="{ left: `${m.lo}%`, width: `${Math.max(m.hi - m.lo, 0.5)}%` }" />
        <div class="meter-fill" :class="m.inside ? 'bg-success' : 'bg-warning'"
             :style="{ width: `${Math.min(m.pct, 100)}%` }" />
      </div>
      <div class="text-body-small" :class="m.inside ? 'text-success' : 'text-warning'">
        <v-icon :icon="m.inside ? 'mdi-check-circle-outline' : 'mdi-alert-outline'" size="small" aria-hidden="true" />
        {{ m.note }}
      </div>
    </div>
    <p class="text-body-small text-secondary">The outlined part of each bar is the agreed range.</p>
  </div>
</template>

<style scoped>
.meter {
  position: relative;
  height: 14px;
  margin: 4px 0;
  border-radius: 7px;
  background: #e3e0f7;
  overflow: hidden;
}
.meter-fill {
  position: absolute;
  inset: 0 auto 0 0;
  opacity: 0.85;
}
.meter-band {
  position: absolute;
  top: 0;
  bottom: 0;
  border: 2px solid rgb(var(--v-theme-primary));
  border-radius: 4px;
  z-index: 1;
}
</style>
