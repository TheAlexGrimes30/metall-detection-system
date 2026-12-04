<script setup lang="ts">
import { defectTone, lines } from '../../../entities/inspection'
import type { Inspection } from '../../../entities/inspection'
import { numberLabel } from '../../../shared/lib/format'
import { useAnalytics } from '../model'
import BarChart from './BarChart.vue'
import '../../../styles/pages/analytics.css'

const props = defineProps<{ items: Inspection[]; onOpen: (path: string) => void }>()
const { days, line, type, product, products, metrics, dynamics, classes, byLine, mostRecent, sampleGroups, topLine, types } = useAnalytics(() => props.items)

function openInspection(event: MouseEvent, id: string) {
  if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  props.onOpen('/detection/' + id)
}
</script>

<template>
  <header class="page-header">
    <div><h1>Аналитика по дефектам</h1><p>Metal Detection System · Контроль качества металлопроката</p></div>
  </header>
  <section class="card analytics-filters" aria-label="Фильтры аналитики">
    <label>Период
      <select v-model.number="days" aria-label="Период"><option :value="7">7 дней</option><option :value="30">30 дней</option></select>
    </label>
    <label>Линия
      <select v-model="line" aria-label="Линия"><option value="">Все линии</option><option v-for="value in lines" :key="value">{{ value }}</option></select>
    </label>
    <label>Класс
      <select v-model="type" aria-label="Класс"><option value="">Все классы</option><option v-for="value in types" :key="value">{{ value }}</option></select>
    </label>
    <label>Изделие
      <select v-model="product" aria-label="Изделие"><option value="">Все изделия</option><option v-for="value in products" :key="value">{{ value }}</option></select>
    </label>
  </section>
  <dl class="card metrics">
    <div v-for="metric in metrics" :key="metric.label"><dt>{{ metric.label }}</dt><dd>{{ metric.value }}</dd></div>
  </dl>
  <div class="card analytics-grid">
    <BarChart title="Динамика дефектов" :bars="dynamics" />
    <BarChart title="Распределение по классам" :bars="classes" />
  </div>
  <div class="card analytics-grid">
    <section>
      <h2>Аналитика одного изделия</h2>
      <p v-if="!mostRecent" class="muted">Нет проверок по выбранным фильтрам.</p>
      <template v-else>
        <a :href="'/detection/' + mostRecent.id" @click="openInspection($event, mostRecent.id)">Изделие #{{ mostRecent.id }} · {{ mostRecent.product }}</a>
        <div class="sample-strip">
          <span v-for="group in sampleGroups" :key="group.label" class="pill" :class="'defect-' + (defectTone[group.label] ?? 'blue')">{{ group.label }}</span>
          <span v-if="!sampleGroups.length">Нет обнаружений выбранного класса</span>
        </div>
        <div v-if="sampleGroups.length" class="table-scroll">
          <table>
            <thead><tr><th scope="col">Дефект</th><th scope="col">Количество</th><th scope="col">Уверенность</th></tr></thead>
            <tbody><tr v-for="group in sampleGroups" :key="group.label">
              <td>{{ group.label }}</td><td>{{ group.count }}</td><td>{{ numberLabel.format(group.confidence) }}</td>
            </tr></tbody>
          </table>
        </div>
      </template>
    </section>
    <section>
      <h2>Общая аналитика по изделиям</h2>
      <p v-if="topLine.value" class="defect-blue">Больше всего дефектов · {{ topLine.label }} ({{ topLine.value }})</p>
      <BarChart title="Дефекты по линиям" :bars="byLine" />
    </section>
  </div>
</template>
