<script setup lang="ts">
import { RouterView } from 'vue-router'
</script>

<template>
  <RouterView />
</template>

<style>
/* 全局重置 */
body {
  margin: 0;
  padding: 0;
  font-family: "PingFang SC", "Microsoft YaHei", sans-serif; /* 优化中文字体 */
  -webkit-font-smoothing: antialiased;
  background-color: #f0f2f5; /* 核心：这里设置全局浅灰底色 */
  color: #333;
}

#app {
  width: 100vw;
  height: 100vh;
  overflow: hidden; /* 防止出现双重滚动条 */
}

/* 滚动条美化 (可选) */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
::-webkit-scrollbar-thumb {
  background: #ccc;
  border-radius: 3px;
}
</style>