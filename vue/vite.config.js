import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  // sockjs-client 内部引用了 Node 的 global 对象，浏览器里不存在，
  // 不重定向会导致整个模块图抛 ReferenceError、Vue 无法挂载（页面白屏）。
  define: {
    global: 'globalThis',
  },
  optimizeDeps: {
    // 预构建依赖由 esbuild 处理，需单独声明 define 才能生效
    esbuildOptions: {
      define: { global: 'globalThis' },
    },
  },
  server: {
    port: 5173,
    // 项目位于 WSL 的 /mnt 挂载盘（9P 文件系统），inotify 事件常常丢失，
    // 导致改完源码页面不更新。开启轮询以保证热更新可靠。
    watch: { usePolling: true, interval: 1000 },
    proxy: {
      // 前端只对接 Spring Boot 网关
      '/api': { target: 'http://localhost:8080', changeOrigin: true },
      // 数据更新服务（爬虫编排 + 每日自动更新）：/crawl -> 5002
      '/crawl': {
        target: 'http://localhost:5002',
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/crawl/, ''),
      },
      // Flask AI 中台（胜率预测 / 赛事前瞻）：/ai -> 5000（不重写，Flask 路由本身带 /ai 前缀）
      '/ai': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
    }
  }
})
