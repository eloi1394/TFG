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
  <PageHeader title="Members & free time" />
  <WeekPicker />

  <!-- sketch 3: side by side on wide screens (1920 px), one under the other below that -->
  <v-row dense>
    <v-col cols="12" xl="8"><FreeTimeCard /></v-col>
    <v-col cols="12" xl="4"><SplitCard /></v-col>
  </v-row>
</template>
