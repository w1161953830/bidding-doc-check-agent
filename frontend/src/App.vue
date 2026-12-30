<script setup lang="ts">
import { onMounted } from 'vue'
import { ElButton } from 'element-plus/es/components/button/index'
import { useService } from './service'

const service = useService()
onMounted(() => service.check())
</script>

<template>
  <header>
    <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="#175bd4" />
      <path
        d="M8 9h16M8 15h8M8 21h4m4-1 3 3 6-8"
        stroke="white"
        stroke-width="2.2"
        fill="none"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
    采购文件核对助手
    <span>本地版</span>
  </header>
  <main>
    <section :class="{ failed: !service.checking && !service.version }">
      <div class="title">服务连接检查</div>
      <div class="summary" role="status">
        <svg width="50" height="50" viewBox="0 0 50 50" aria-hidden="true">
          <circle cx="25" cy="25" r="25" fill="currentColor" opacity=".1" />
          <circle cx="25" cy="25" r="13" stroke="currentColor" stroke-width="2" fill="none" />
          <path
            :d="
              service.checking
                ? 'M25 18v7l5 3'
                : service.version
                  ? 'M19 25l4 4 8-9'
                  : 'M25 19v7m0 5v.2'
            "
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            fill="none"
          />
        </svg>
        <div>
          <h1>
            {{
              service.checking
                ? '正在检查本地服务'
                : service.version
                  ? '本地服务已连接'
                  : '无法连接本地服务'
            }}
          </h1>
          <p>
            {{
              service.checking
                ? '等待服务响应…'
                : service.version
                  ? '当前页面仅检查连接，不会读取采购文件。'
                  : '请确认本机的 FastAPI 服务已在 8766 端口启动，然后重试。'
            }}
          </p>
        </div>
      </div>
      <dl>
        <div>
          <dt>运行模式</dt>
          <dd>仅本机</dd>
        </div>
        <div>
          <dt>服务版本</dt>
          <dd>{{ service.version || '—' }}</dd>
        </div>
        <div>
          <dt>上次检查</dt>
          <dd>{{ service.checkedAt || '—' }}</dd>
        </div>
      </dl>
      <ElButton type="primary" :loading="service.checking" @click="service.check()"
        >重新检查</ElButton
      >
    </section>
    <aside>文件核对与修订功能仍在 v1.1 原型中使用。</aside>
  </main>
</template>
