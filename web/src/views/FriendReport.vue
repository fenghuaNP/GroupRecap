<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { fetchFriendSummary, friendExportUrl } from '../api/friends'

const route = useRoute()
const id = String(route.params.id)
const ready = ref(false)
const loaded = ref(false)
const error = ref('')
const includeQuotes = ref(false)
const exportUrl = computed(() => friendExportUrl(id, includeQuotes.value))
const previewUrl = `/api/friends/tasks/${encodeURIComponent(id)}/summary/preview`

onMounted(async () => {
  try {
    await fetchFriendSummary(id)
    ready.value = true
  } catch (err) {
    error.value = (err as Error).message
  }
})
</script>

<template>
  <section class="friend-report-wrap">
    <header class="report-toolbar">
      <RouterLink class="btn btn-sm" :to="{ name: 'friends' }">返回好友年度</RouterLink>
      <span v-if="ready" class="report-edition">完整年度读本 · 34 页</span>
      <div v-if="ready" class="export-options">
        <label><input v-model="includeQuotes" type="checkbox" /> 导出包含聊天原句</label>
        <a class="btn btn-primary btn-sm" :href="exportUrl" download>导出独立 HTML</a>
      </div>
    </header>
    <p v-if="error" class="desk-alert" role="alert">{{ error }} <RouterLink class="btn btn-sm" :to="{ name: 'friends' }">返回</RouterLink></p>
    <p v-else-if="!ready || !loaded" class="desk-state">正在翻开完整双人年度报告…</p>
    <iframe v-if="ready" v-show="loaded" class="friend-report-frame" :src="previewUrl" title="双人年度完整报告" @load="loaded = true"></iframe>
  </section>
</template>

<style scoped>
.friend-report-wrap{width:100%;min-width:0;flex:1;height:100%;min-height:0;display:flex;flex-direction:column;background:#dcdfe8}.report-toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 16px;background:var(--panel);border-bottom:1px solid var(--border)}.report-edition{font-size:12px;color:var(--muted);margin-right:auto}.export-options{display:flex;align-items:center;gap:13px}.export-options label{font-size:12px;color:var(--muted)}.friend-report-frame{display:block;width:100%;height:100%;min-height:0;flex:1;border:0;background:#f5f6fa}@media(max-width:720px){.report-toolbar{align-items:flex-start;flex-wrap:wrap}.report-edition{order:3;flex-basis:100%}.export-options{flex-direction:column;align-items:flex-end;gap:5px}}
</style>
