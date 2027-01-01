<script setup>
import { onMounted } from 'vue'
import { useSessionStore } from '@/stores/session'
import FreeTimeCard from '@/components/FreeTimeCard.vue'
import SplitCard from '@/components/SplitCard.vue'
import WeekPicker from '@/components/WeekPicker.vue'
import PageHeader from '@/components/ui/PageHeader.vue'

// Members & free time (sketch 3, U5): everyone's free time of the week in one table (my row editable) and the
// household's agreed split with steppers.
const session = useSessionStore()
onMounted(() => session.refreshHousehold()) // someone may have joined since the page loaded
</script>

<template>
  <PageHeader title="Members & free time">
    Everyone's free time this week, and how the household agreed to share the work.
  </PageHeader>
  <WeekPicker />

  <div class="d-flex flex-column ga-6">
    <FreeTimeCard />
    <SplitCard />
  </div>
</template>
