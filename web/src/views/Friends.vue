<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import WorkspaceIcon from '../components/WorkspaceIcon.vue'
import { fetchQQConnection, napcatAction, type QQConnection } from '../api/napcat'
import {
  friendAction, friendBusy, friendReady, fetchFriendTask, fetchFriendTasks, fetchFriends,
  type FriendTask, type QQFriend,
} from '../api/friends'

const router = useRouter()
const connection = ref<QQConnection | null>(null)
const friends = ref<QQFriend[]>([])
const tasks = ref<FriendTask[]>([])
const query = ref('')
const selectedUid = ref('')
const year = ref(new Date().getFullYear())
const activeId = ref('')
const loaded = ref(false)
const busy = ref(false)
const connectionBusy = ref(false)
const error = ref('')
const notice = ref('')
const activeTask = ref<FriendTask | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined
let connectionTimer: ReturnType<typeof setTimeout> | undefined
let closed = false

const years = computed(() => Array.from({ length: 10 }, (_, index) => new Date().getFullYear() - index))
const filtered = computed(() => {
  const needle = query.value.trim().toLocaleLowerCase()
  if (!needle) return friends.value
  return friends.value.filter(friend => [friend.name, friend.nickname, friend.remark, friend.id]
    .some(value => value.toLocaleLowerCase().includes(needle)))
})
const selectedFriend = computed(() => friends.value.find(friend => friend.uid === selectedUid.value) ?? null)
const savedTask = computed(() => tasks.value.find(task => task.friend_uid === selectedUid.value && task.year === year.value) ?? null)
const currentTask = computed(() => activeTask.value ?? savedTask.value)
const anotherBusy = computed(() => tasks.value.some(task => friendBusy(task.status) && task.id !== currentTask.value?.id))
const loggedIn = computed(() => Boolean(connection.value?.connected && connection.value.account?.online !== false && connection.value.account?.uin))
const connectionLabel = computed(() => {
  if (loggedIn.value) return 'QQ 已连接'
  if (connection.value?.running) return '等待 QQ 登录'
  return 'QQ 未连接'
})

function selectFriend(friend: QQFriend) {
  selectedUid.value = friend.uid
  activeTask.value = null
  activeId.value = ''
  error.value = ''
}

function selectTask(task: FriendTask) {
  const friend = friends.value.find(row => row.uid === task.friend_uid)
  if (friend) selectedUid.value = friend.uid
  else selectedUid.value = task.friend_uid
  year.value = task.year
  activeTask.value = task
  activeId.value = task.id
  error.value = ''
}

async function refreshTasks() {
  try {
    tasks.value = await fetchFriendTasks()
    if (activeId.value) {
      activeTask.value = tasks.value.find(task => task.id === activeId.value) ?? null
      if (activeTask.value && !friendBusy(activeTask.value.status)) return
    }
  } catch (err) {
    error.value = (err as Error).message
  }
}

async function poll() {
  clearTimeout(timer)
  if (!activeId.value) return
  try {
    activeTask.value = await fetchFriendTask(activeId.value)
    const index = tasks.value.findIndex(task => task.id === activeId.value)
    if (index >= 0 && activeTask.value) tasks.value[index] = activeTask.value
    if (activeTask.value && friendBusy(activeTask.value.status) && !closed) timer = setTimeout(poll, 1200)
  } catch (err) {
    error.value = (err as Error).message
  }
}

async function start() {
  const friend = selectedFriend.value
  if (!friend || !loggedIn.value) return
  busy.value = true
  error.value = ''
  try {
    const task = await friendAction<FriendTask>('/tasks', { ...friend, year: year.value })
    activeTask.value = task
    activeId.value = task.id
    await refreshTasks()
    if (friendReady(task.status)) await openReport()
    else await poll()
  } catch (err) { error.value = (err as Error).message }
  finally { busy.value = false }
}

async function pause() {
  const task = currentTask.value
  if (!task) return
  busy.value = true
  try {
    clearTimeout(timer)
    activeTask.value = await friendAction<FriendTask>(`/tasks/${task.id}/pause`)
    await refreshTasks()
    await poll()
  } catch (err) { error.value = (err as Error).message }
  finally { busy.value = false }
}

async function resume() {
  const task = currentTask.value
  if (!task) return
  busy.value = true
  try {
    activeTask.value = await friendAction<FriendTask>(`/tasks/${task.id}/resume`)
    activeId.value = task.id
    await poll()
  } catch (err) { error.value = (err as Error).message }
  finally { busy.value = false }
}

async function refresh() {
  const task = currentTask.value
  if (!task) return
  busy.value = true
  error.value = ''
  try {
    activeTask.value = await friendAction<FriendTask>(`/tasks/${task.id}/refresh`)
    activeId.value = task.id
    await poll()
  } catch (err) { error.value = (err as Error).message }
  finally { busy.value = false }
}

async function openReport() {
  const task = currentTask.value
  if (!task || !friendReady(task.status)) return
  busy.value = true
  error.value = ''
  try {
    await friendAction(`/tasks/${task.id}/summary`)
    await router.push({ name: 'friend-report', params: { id: task.id } })
  } catch (err) { error.value = (err as Error).message }
  finally { busy.value = false }
}

async function pollConnection() {
  clearTimeout(connectionTimer)
  const wasLoggedIn = loggedIn.value
  try {
    connection.value = await fetchQQConnection()
    if (loggedIn.value && !wasLoggedIn) await loadFriends()
  } catch (err) {
    error.value = (err as Error).message
  } finally {
    if (!closed && connection.value?.running && !loggedIn.value) {
      connectionTimer = setTimeout(pollConnection, 3000)
    }
  }
}

async function changeConnection(path: '/start' | '/stop') {
  if (connectionBusy.value) return
  connectionBusy.value = true
  error.value = ''
  try {
    await napcatAction(path)
    connection.value = await fetchQQConnection()
    if (loggedIn.value) await loadFriends()
    await pollConnection()
  } catch (err) { error.value = (err as Error).message }
  finally { connectionBusy.value = false }
}

async function loadFriends() {
  try {
    friends.value = await fetchFriends(true)
    if (!selectedUid.value && friends.value.length) selectedUid.value = friends.value[0].uid
  } catch { /* A fresh request below gives the actionable connection error. */ }
  try {
    friends.value = await fetchFriends()
    if (!selectedUid.value && friends.value.length) selectedUid.value = friends.value[0].uid
    notice.value = ''
  } catch (err) {
    notice.value = friends.value.length ? '好友列表刷新失败，当前显示本机缓存。' : (err as Error).message
  }
}

onMounted(async () => {
  try {
    const [status, saved] = await Promise.all([fetchQQConnection(), fetchFriendTasks()])
    connection.value = status
    tasks.value = saved
    await loadFriends()
    if (connection.value?.running && !loggedIn.value) void pollConnection()
  } catch (err) { error.value = (err as Error).message }
  finally { loaded.value = true }
})
onBeforeUnmount(() => { closed = true; clearTimeout(timer); clearTimeout(connectionTimer) })
</script>

<template>
  <section class="desk-page friends-page">
    <header class="desk-heading">
      <div><p class="friend-kicker">TWO OF US</p><h1>好友年度</h1><p class="muted">读取一位 QQ 好友的私聊记录，生成只属于你们两个人的年度报告。</p></div>
      <button class="btn" :disabled="busy" @click="loadFriends"><WorkspaceIcon name="refresh" :size="16" /> 刷新好友</button>
    </header>

    <div class="privacy-note"><WorkspaceIcon name="info" :size="17" /><span>全程只读，不发送消息；聊天原文和统计结果只保存在本机，报告生成不调用 AI。</span></div>
    <p v-if="error" class="desk-alert" role="alert">{{ error }} <button class="btn btn-sm" @click="error = ''">关闭</button></p>
    <p v-if="notice" class="desk-note" role="status">{{ notice }}</p>
    <p v-if="!loaded" class="desk-state">正在读取本机好友与年度任务…</p>

    <template v-else>
      <div v-if="!loggedIn" class="friend-connect card">
        <span class="friend-connect-icon"><WorkspaceIcon name="history" :size="25" /></span>
        <div><h2>{{ connectionLabel }}</h2><p class="muted">{{ connection?.message || 'NapCat 尚未连接' }}。启动后在 QQ 窗口登录或完成验证，无需离开好友年度。</p></div>
        <div class="friend-connection-actions">
          <button v-if="!connection?.running && !connection?.connected" class="btn btn-primary" :disabled="connectionBusy || !connection?.prepared" @click="changeConnection('/start')">{{ connectionBusy ? '正在启动…' : '启动 QQ 连接' }}</button>
          <button v-else class="btn" :disabled="connectionBusy" @click="changeConnection('/stop')">{{ connectionBusy ? '正在停止…' : '停止连接' }}</button>
          <RouterLink class="btn btn-sm" :to="{ name: 'new' }">连接设置</RouterLink>
        </div>
      </div>
      <div v-else class="friend-online">
        <span><i aria-hidden="true"></i><strong>QQ 已连接</strong> · {{ connection?.account?.nick || '当前账号' }}</span>
        <button class="btn btn-sm" :disabled="connectionBusy" @click="changeConnection('/stop')">{{ connectionBusy ? '正在停止…' : '断开连接' }}</button>
      </div>

      <div class="friend-workspace">
        <section class="friend-picker card" aria-labelledby="friend-picker-title">
          <div class="picker-heading"><h2 id="friend-picker-title">选择好友</h2><span class="pill">{{ friends.length }} 位</span></div>
          <label class="friend-search"><WorkspaceIcon name="search" :size="16" /><input v-model="query" type="search" placeholder="搜索备注、昵称或 QQ 号" aria-label="搜索好友" /></label>
          <div class="friend-list" role="listbox" aria-label="QQ 好友">
            <button v-for="friend in filtered" :key="friend.uid" class="friend-option" :class="{ selected: selectedUid === friend.uid }"
              role="option" :aria-selected="selectedUid === friend.uid" @click="selectFriend(friend)">
              <span class="friend-avatar">{{ (friend.name || friend.id).slice(0, 1) }}</span>
              <span><strong>{{ friend.name }}</strong><small>{{ friend.remark && friend.nickname && friend.remark !== friend.nickname ? friend.nickname : `QQ ${friend.id}` }}</small></span>
              <i aria-hidden="true">→</i>
            </button>
            <p v-if="!filtered.length" class="empty-friend">{{ friends.length ? '没有匹配的好友' : '还没有可读取的好友列表' }}</p>
          </div>
        </section>

        <section class="friend-stage card" aria-live="polite">
          <template v-if="selectedFriend || currentTask">
            <header class="stage-head"><span class="friend-avatar large">{{ (selectedFriend?.name || currentTask?.friend_name || '友').slice(0, 1) }}</span>
              <div><p class="friend-kicker">ANNUAL RECAP</p><h2>{{ selectedFriend?.name || currentTask?.friend_name }}</h2><p class="muted">{{ selectedFriend?.nickname || 'QQ 好友' }}</p></div>
            </header>
            <label class="field year-field">总结年份<select v-model.number="year" class="input" :disabled="busy || friendBusy(currentTask?.status || '')" @change="activeTask = null; activeId = ''"><option v-for="item in years" :key="item" :value="item">{{ item }} 年</option></select></label>

            <div v-if="currentTask" class="friend-progress" :class="{ ready: friendReady(currentTask.status) }">
              <div class="progress-heading"><span class="pill" :class="{ 'pill-accent': friendReady(currentTask.status) }">{{ friendReady(currentTask.status) ? '全年已复核' : friendBusy(currentTask.status) ? '正在读取' : '已保存断点' }}</span><strong>{{ currentTask.messages.toLocaleString('zh-CN') }} 条</strong></div>
              <h3>{{ currentTask.message }}</h3>
              <progress :value="currentTask.progress" :max="1" :aria-label="`${year} 年好友私聊读取进度`" />
              <div class="progress-meta"><span>{{ Math.floor(currentTask.progress * 100) }}%</span><span>已读取 {{ currentTask.pages }} 页</span></div>
              <p v-if="currentTask.note" class="muted tiny">{{ currentTask.note }}</p>
            </div>
            <div v-else class="friend-empty"><span>“</span><h3>准备翻开 {{ year }} 年</h3><p>将按周读取整个自然年，逐段复核首尾消息；失败会自动缩页重试，不会把会话首屏或单次空页当作完整年度。</p></div>

            <footer class="stage-actions">
              <button v-if="friendBusy(currentTask?.status || '')" class="btn" :disabled="busy" @click="pause">暂停并保存断点</button>
              <button v-if="currentTask && !friendBusy(currentTask.status) && !friendReady(currentTask.status)" class="btn btn-primary" :disabled="busy || anotherBusy || !loggedIn" @click="resume">继续读取</button>
              <button v-if="currentTask && friendReady(currentTask.status)" class="btn" :disabled="busy || anotherBusy || !loggedIn" @click="refresh">更新记录</button>
              <button v-if="currentTask && friendReady(currentTask.status)" class="btn btn-primary" :disabled="busy" @click="openReport">{{ busy ? '正在生成…' : currentTask.hasSummary ? '打开双人年度报告' : '生成并打开年度报告' }}</button>
              <button v-if="!currentTask" class="btn btn-primary btn-large" :disabled="busy || !selectedFriend || !loggedIn || anotherBusy" @click="start"><WorkspaceIcon name="new" :size="17" />{{ busy ? '正在创建…' : '读取并生成年度报告' }}</button>
            </footer>
            <p v-if="anotherBusy" class="muted tiny">另一份好友记录正在读取，请先暂停或等待完成。</p>
          </template>
          <div v-else class="friend-empty standalone"><span>×</span><h3>从左侧选择一位好友</h3><p>你们的发言节奏、高频内容和年度回忆，会在这里开始整理。</p></div>
        </section>
      </div>

      <section v-if="tasks.length" class="saved-friends" aria-labelledby="saved-friends-title">
        <div class="saved-heading"><h2 id="saved-friends-title">本机好友年度记录</h2><span class="muted">{{ tasks.length }} 份</span></div>
        <div class="saved-grid">
          <button v-for="task in tasks" :key="task.id" class="saved-card" :class="{ active: currentTask?.id === task.id }" @click="selectTask(task)">
            <span class="friend-avatar">{{ task.friend_name.slice(0, 1) }}</span><span><strong>{{ task.friend_name }}</strong><small>{{ task.year }} 年 · {{ task.messages.toLocaleString('zh-CN') }} 条</small></span>
            <span class="pill" :class="{ 'pill-accent': friendReady(task.status) }">{{ friendReady(task.status) ? '可打开' : friendBusy(task.status) ? '读取中' : '可续传' }}</span>
          </button>
        </div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.friends-page{max-width:1240px}.friend-kicker{margin:0 0 5px;color:var(--accent);font-size:11px;font-weight:750;letter-spacing:.18em}.privacy-note{display:flex;align-items:center;gap:9px;padding:12px 15px;margin:18px 0;background:var(--accent-soft);border-radius:var(--radius-sm);font-size:var(--text-sm);color:var(--accent)}.friend-connect{display:flex;align-items:center;gap:16px;padding:18px;margin-bottom:18px}.friend-connect>div:nth-child(2){flex:1}.friend-connect h2{font-size:var(--text-lg)}.friend-connect p{margin:4px 0 0}.friend-connection-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.friend-online{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 15px;margin-bottom:18px;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--panel);font-size:var(--text-sm)}.friend-online>span{display:flex;align-items:center;gap:6px}.friend-online i{width:8px;height:8px;border-radius:50%;background:#38a169;box-shadow:0 0 0 4px #38a16918}.friend-connect-icon{display:grid;place-items:center;width:48px;height:48px;border-radius:15px;background:var(--accent-soft);color:var(--accent)}.friend-workspace{display:grid;grid-template-columns:minmax(250px,.85fr) minmax(0,1.65fr);gap:18px;align-items:start}.friend-picker{padding:17px;min-width:0}.picker-heading,.saved-heading,.progress-heading,.progress-meta{display:flex;justify-content:space-between;align-items:center;gap:10px}.picker-heading h2,.saved-heading h2{font-size:var(--text-lg)}.friend-search{display:flex;align-items:center;gap:8px;padding:9px 11px;margin:12px 0;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--panel-2);color:var(--muted)}.friend-search input{width:100%;min-width:0;border:0;outline:0;background:transparent;color:inherit;font:inherit}.friend-list{display:grid;gap:5px;max-height:480px;overflow:auto}.friend-option{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:10px;padding:9px;border:1px solid transparent;border-radius:var(--radius-sm);background:transparent;text-align:left}.friend-option:hover{background:var(--panel-2)}.friend-option.selected{background:var(--accent-soft);border-color:var(--accent)}.friend-option>span:nth-child(2){min-width:0}.friend-option strong,.friend-option small,.saved-card strong,.saved-card small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.friend-option small,.saved-card small{margin-top:3px;color:var(--muted)}.friend-option i{opacity:0;color:var(--accent);font-style:normal}.friend-option.selected i{opacity:1}.friend-avatar{display:grid;place-items:center;flex:none;width:38px;height:38px;border-radius:13px;background:linear-gradient(145deg,var(--accent-soft),var(--panel-2));color:var(--accent);font-weight:750}.friend-avatar.large{width:58px;height:58px;border-radius:18px;font-size:22px}.empty-friend{padding:25px 8px;text-align:center;color:var(--muted)}.friend-stage{padding:25px;min-height:440px;display:flex;flex-direction:column}.stage-head{display:flex;align-items:center;gap:15px}.stage-head h2{margin:0;font-size:27px;overflow-wrap:anywhere}.stage-head p{margin-bottom:0}.year-field{max-width:180px;margin:25px 0 18px}.friend-progress{padding:18px;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--panel-2)}.friend-progress.ready{background:var(--accent-soft);border-color:var(--accent)}.friend-progress h3{margin:16px 0 12px;font-size:var(--text-body);line-height:1.6}.friend-progress progress{width:100%;height:8px;accent-color:var(--accent)}.progress-meta{font-size:11px;color:var(--muted)}.friend-empty{padding:30px 12px;text-align:center;color:var(--muted)}.friend-empty>span{display:block;color:var(--accent);font-size:62px;line-height:1}.friend-empty h3{color:var(--text);font-size:21px;margin:12px 0}.friend-empty p{max-width:420px;margin:auto;line-height:1.8}.friend-empty.standalone{margin:auto}.stage-actions{display:flex;flex-wrap:wrap;gap:9px;margin-top:auto;padding-top:25px}.btn-large{padding:12px 21px}.saved-friends{margin-top:28px}.saved-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:12px}.saved-card{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:10px;padding:13px;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--panel);text-align:left}.saved-card:hover,.saved-card.active{border-color:var(--accent);background:var(--accent-soft)}.saved-card>span:nth-child(2){min-width:0}.saved-card .pill{font-size:10px}@media(max-width:850px){.friend-workspace{grid-template-columns:1fr}.friend-list{max-height:250px}.saved-grid{grid-template-columns:1fr 1fr}.friend-stage{min-height:400px}}@media(max-width:540px){.saved-grid{grid-template-columns:1fr}.friend-connect{align-items:flex-start;flex-wrap:wrap}.friend-stage{padding:19px}.friends-page .desk-heading{align-items:flex-start}.friends-page .desk-heading>.btn{font-size:12px}}
</style>
