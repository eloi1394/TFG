<script setup>
import { onMounted } from 'vue'
import { useSessionStore } from '@/stores/session'
import FreeTimeCard from '@/components/FreeTimeCard.vue'
import SplitCard from '@/components/SplitCard.vue'
import WeekPicker from '@/components/WeekPicker.vue'
import PageHeader from '@/components/ui/PageHeader.vue'

// Members & free time (sketch 3): my free time for this week and the household's agreed split.
// U5 adds everyone's free time at a glance.
const session = useSessionStore()
onMounted(() => session.refreshHousehold()) // someone may have joined since the page loaded
</script>

<template>
  <PageHeader title="Members & free time">
    Your free time this week, and how the household agreed to share the work.
  </PageHeader>
  <WeekPicker />

  <div class="d-flex flex-column ga-6">
    <FreeTimeCard />
    <SplitCard />
  </div>
</template>
