<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ title: string; bars: { label: string; value: number }[] }>()
const max = computed(() => Math.max(1, ...props.bars.map(({ value }) => value)))
</script>

<template>
  <section class="chart">
    <h2>{{ title }}</h2>
    <p v-if="!bars.some(bar => bar.value)" class="chart-empty muted">Нет дефектов за выбранный период.</p>
    <ul v-else class="chart-bars" :aria-label="title">
      <li v-for="bar in bars" :key="bar.label" :title="bar.label + ' · ' + bar.value">
        <div class="chart-track">
          <span class="chart-bar" :style="{ height: bar.value / max * 100 + '%' }" aria-hidden="true"></span>
        </div>
        <span class="chart-label">{{ bar.label }}</span><span class="sr-only"> — {{ bar.value }}</span>
      </li>
    </ul>
  </section>
</template>
