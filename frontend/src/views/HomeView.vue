<script setup lang="ts">
import { onMounted, ref, nextTick, computed } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
import { marked } from 'marked' // ✨ 引入 Markdown 解析器

// ==============================
// 1. 类型定义 & 状态
// ==============================
interface WatchlistItem {
  ts_code: string
  symbol: string
  name: string
  price?: number
  pct?: number
}
interface SearchResult {
  ts_code: string
  symbol: string
  name: string
}

const searchInput = ref('')
const searchResults = ref<SearchResult[]>([])
const showSearchResults = ref(false)
const watchlist = ref<WatchlistItem[]>([])
const currentCode = ref('')
// ✨ 新增：根据代码查找股票名称
const currentStockName = computed(() => {
  const stock = watchlist.value.find((item) => item.ts_code === currentCode.value)
  // 如果找到了就显示名字，没找到（比如刚加载）就显示代码兜底
  return stock ? stock.name : currentCode.value
})
const latestDate = ref('--年--月--日')

const mainChartRef = ref<HTMLElement | null>(null)
const subChartRef = ref<HTMLElement | null>(null)
const sliderChartRef = ref<HTMLElement | null>(null) // 这个是滑块图表的引用
let mainChart: echarts.ECharts | null = null
let subChart: echarts.ECharts | null = null
let sliderChart: echarts.ECharts | null = null // 这个是滑块图表实例

// ✨ AI 相关状态，最新新增的
const aiResult = ref<any>(null)
const isAiLoading = ref(false)

const isInWatchlist = (ts_code: string) => watchlist.value.some((item) => item.ts_code === ts_code)

// ✨ 计算属性：解析 Markdown，最新新增的
const parsedReport = computed(() => {
  if (!aiResult.value || !aiResult.value.report) return ''
  return marked(aiResult.value.report)
})

// ✨ 计算属性：评分颜色，最新新增的
const scoreColorClass = computed(() => {
  const score = aiResult.value?.score || 0
  if (score > 20) return 'bg-red'
  if (score < -20) return 'bg-green'
  return 'bg-grey'
})

// ==============================
// 2. API 逻辑
// ==============================
const fetchWatchlist = async () => {
  try {
    const res = await axios.get('http://localhost:8000/watchlist')
    watchlist.value = res.data
    if (watchlist.value.length > 0 && !currentCode.value) {
      selectStock(watchlist.value[0].ts_code)
    } else if (watchlist.value.length === 0) {
      currentCode.value = ''
      mainChart?.dispose()
      subChart?.dispose()
    }
  } catch (error) {
    console.error(error)
  }
}

const handleSearchInput = async () => {
  if (!searchInput.value) {
    searchResults.value = []
    showSearchResults.value = false
    return
  }
  try {
    const res = await axios.get(`http://localhost:8000/search?q=${searchInput.value}`)
    searchResults.value = res.data
    showSearchResults.value = true
  } catch (error) {
    console.error(error)
  }
}

const handleSearchResultClick = async (item: SearchResult) => {
  // 1. 如果已经在列表里，直接选中并清理搜索框
  if (isInWatchlist(item.ts_code)) {
    selectStock(item.ts_code)
    searchInput.value = ''
    showSearchResults.value = false
    return
  }

  try {
    // 2. 发送请求，并接收后端返回的结果 (res)
    const res = await axios.post(`http://localhost:8000/watchlist/add?ts_code=${item.ts_code}`)

    // 3. 清理搜索状态
    searchInput.value = ''
    showSearchResults.value = false

    // ✨ 核心修改：判断后端是否返回了最新的数据对象 (res.data.data)
    // 注意：前提是你已经按上一步修改了后端 main.py，让它返回 "data": {...}
    if (res.data && res.data.data) {
      const newStock = res.data.data

      // 直接把它推入前端的 watchlist 数组，这样界面会瞬间更新出价格
      watchlist.value.push(newStock)

      // 立即选中它
      selectStock(item.ts_code)
    } else {
      // 兜底方案：如果后端没返回 data，再退化成重新拉取列表
      await fetchWatchlist()
      selectStock(item.ts_code)
    }
  } catch (error) {
    console.error(error)
    alert('添加失败')
  }
}

const removeFromWatchlist = async (ts_code: string) => {
  try {
    const indexToRemove = watchlist.value.findIndex((i) => i.ts_code === ts_code)
    await axios.delete(`http://localhost:8000/watchlist/remove/${ts_code}`)
    await fetchWatchlist()
    if (watchlist.value.length === 0) {
      currentCode.value = ''
      mainChart?.clear()
      subChart?.clear()
    } else if (currentCode.value === ts_code) {
      const targetIndex = indexToRemove > 0 ? indexToRemove - 1 : 0
      if (watchlist.value[targetIndex]) selectStock(watchlist.value[targetIndex].ts_code)
    }
  } catch (error) {
    console.error(error)
  }
}

// ✨ 新增：调用 AI 分析接口
const generateAIReport = async () => {
  if (!currentCode.value) return
  isAiLoading.value = true
  aiResult.value = null // 清空旧结果

  try {
    const res = await axios.post(`http://localhost:8000/ai/analysis/${currentCode.value}`)
    aiResult.value = res.data
  } catch (error) {
    alert('AI 分析失败，请检查后端日志或余额')
  } finally {
    isAiLoading.value = false
  }
}
// ==============================
// 3. 图表核心逻辑
// ==============================
const loadChart = async () => {
  if (!mainChartRef.value || !subChartRef.value || !sliderChartRef.value || !currentCode.value)
    return

  if (mainChart) mainChart.dispose()
  if (subChart) subChart.dispose()
  if (sliderChart) sliderChart.dispose() // ✨

  mainChart = echarts.init(mainChartRef.value)
  subChart = echarts.init(subChartRef.value)
  sliderChart = echarts.init(sliderChartRef.value) // ✨

  mainChart.showLoading()

  try {
    const res = await axios.get(`http://localhost:8000/stock/${currentCode.value}`)
    const data = res.data

    if (!data || data.length === 0) {
      try {
        await axios.post(`http://localhost:8000/sync/daily/${currentCode.value}`)
        loadChart()
        return
      } catch (e) {
        mainChart.hideLoading()
        return
      }
    }

    const lastItem = data[data.length - 1]
    const dateStr = lastItem.trade_date
    latestDate.value = `${dateStr.slice(0, 4)}年${dateStr.slice(4, 6)}月${dateStr.slice(6, 8)}日`

    // --- 数据提取 ---
    const dates = data.map((i: any) => i.trade_date)
    const kLineData = data.map((i: any) => [i.open, i.close, i.low, i.high])
    const volData = data.map((i: any) => ({
      value: i.vol,
      itemStyle: { color: i.close >= i.open ? '#ef232a' : '#14b143' },
    }))

    const ema5 = data.map((i: any) => i.ema5)
    const ema10 = data.map((i: any) => i.ema10)
    const ema20 = data.map((i: any) => i.ema20)
    const ema55 = data.map((i: any) => i.ema55)
    const volMa5 = data.map((i: any) => i.vol_ma5)
    const volMa10 = data.map((i: any) => i.vol_ma10)
    const dif = data.map((i: any) => i.DIF)
    const dea = data.map((i: any) => i.DEA)
    const macd = data.map((i: any) => i.MACD_hist)
    const pdi = data.map((i: any) => i.PDI)
    const mdi = data.map((i: any) => i.MDI)
    const adx = data.map((i: any) => i.ADX)
    const rsi6 = data.map((i: any) => i.rsi6)
    const rsi12 = data.map((i: any) => i.rsi12)
    const rsi24 = data.map((i: any) => i.rsi24)
    const kVal = data.map((i: any) => i.K)
    const dVal = data.map((i: any) => i.D)
    const jVal = data.map((i: any) => i.J)
    // ✨ 提取 OBV 数据及背离信号
    const obvVal = data.map((i: any) => i.OBV)
    // 如果信号为 1，这点的数值就是 OBV 值（让图标标在线上）；否则为 null（不画）
    const obvBullPoints = data.map((i: any) => (i.OBV_Bullish ? i.OBV : null))
    const obvBearPoints = data.map((i: any) => (i.OBV_Bearish ? i.OBV : null))
    // ✨ 新增：提取 MFI 数据及信号
    const mfi = data.map((i: any) => i.MFI)
    // 转换信号为点数据：
    // Sell(1) -> 显示 MFI 值 (画在上面)
    // Buy(-1) -> 显示 MFI 值 (画在下面)
    const mfiSellPoints = data.map((i: any) => (i.MFI_Signal === 1 ? i.MFI : null))
    const mfiBuyPoints = data.map((i: any) => (i.MFI_Signal === -1 ? i.MFI : null))
    // ✨ 新增：提取 AD 数据及背离信号
    const adVal = data.map((i: any) => i.AD)
    const adBullPoints = data.map((i: any) => (i.AD_Bullish ? i.AD : null))
    const adBearPoints = data.map((i: any) => (i.AD_Bearish ? i.AD : null))
    // ✨ 新增：提取 BOLL 数据
    const bollMB = data.map((i: any) => i.BOLL_MB)
    const bollUB = data.map((i: any) => i.BOLL_UB)
    const bollLB = data.map((i: any) => i.BOLL_LB)

    // --- 颜色常量 ---
    const colorEMA5 = '#f5a623'
    const colorEMA10 = '#1890ff'
    const colorEMA20 = '#9c27b0'
    const colorEMA55 = '#333333'
    const bgColor = '#f7f8fa'
    const colorPDI = '#ef232a'
    const colorMDI = '#14b143'
    const colorADX = '#f5a623'
    const colorRSI6 = '#333333'
    const colorRSI12 = '#f5a623'
    const colorRSI24 = '#1890ff'
    const colorK = '#f5a623'
    const colorD = '#1890ff'
    const colorJ = '#9c27b0'
    const colorOBV = '#1890ff' // 蓝色
    const colorMFI = '#9c27b0' // 紫色
    const colorAD = '#333333' // 深灰色
    // ✨ BOLL 颜色
    const colorBOLL_MB = '#666666' // 中轨 (类似 MA)
    const colorBOLL_UP = '#9c27b0' // 上轨 (紫)
    const colorBOLL_DN = '#9c27b0' // 下轨 (紫)

    // --- Title 生成器 ---
    const getMainTitles = (index: number) => {
      const item = data[index]
      if (!item) return []
      return [
        {
          text: `{label|EMA}   {ema5|EMA5:${item.ema5?.toFixed(2) || '--'}}   {ema10|EMA10:${item.ema10?.toFixed(2) || '--'}}   {ema20|EMA20:${item.ema20?.toFixed(2) || '--'}}   {ema55|EMA55:${item.ema55?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '1.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [6, 10],
          textStyle: {
            fontSize: 12,
            rich: {
              label: { color: '#333', fontWeight: 'bold' },
              ema5: { color: colorEMA5 },
              ema10: { color: colorEMA10 },
              ema20: { color: colorEMA20 },
            },
          },
        },
        {
          text: `{label|VOL}   {val|VOL:${item.vol?.toFixed(0) || '--'}}  {ma5|MA5:${item.vol_ma5?.toFixed(0) || '--'}}   {ma10|MA10:${item.vol_ma10?.toFixed(0) || '--'}}`,
          left: '3%',
          top: '78.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: { label: { color: '#333', fontWeight: 'bold' }, val: { color: '#666' } },
          },
        },
      ]
    }

    const getSubTitles = (index: number) => {
      const item = data[index]
      if (!item) return []
      return [
        {
          text: `{label|MACD(10,55,9)}   {dif|DIF:${item.DIF?.toFixed(2) || '--'}}   {dea|DEA:${item.DEA?.toFixed(2) || '--'}}   {macd|MACD:${item.MACD_hist?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '0.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: {
              label: { color: '#333', fontWeight: 'bold' },
              dif: { color: colorEMA5 },
              dea: { color: colorEMA10 },
              macd: { color: colorEMA20 },
            },
          },
        },
        {
          text: `{label|ADX(14)}   {pdi|+DI:${item.PDI?.toFixed(2) || '--'}}   {mdi|-DI:${item.MDI?.toFixed(2) || '--'}}   {adx|ADX:${item.ADX?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '10.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: {
              label: { color: '#333', fontWeight: 'bold' },
              pdi: { color: colorPDI },
              mdi: { color: colorMDI },
              adx: { color: colorADX },
            },
          },
        },
        {
          text: `{label|RSI(6,12,24)}   {r6|RSI6:${item.rsi6?.toFixed(2) || '--'}}   {r12|RSI12:${item.rsi12?.toFixed(2) || '--'}}   {r24|RSI24:${item.rsi24?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '20.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: {
              label: { color: '#333', fontWeight: 'bold' },
              r6: { color: colorRSI6 },
              r12: { color: colorRSI12 },
              r24: { color: colorRSI24 },
            },
          },
        },
        {
          text: `{label|KDJ(9,3,3)}   {k|K:${item.K?.toFixed(2) || '--'}}   {d|D:${item.D?.toFixed(2) || '--'}}   {j|J:${item.J?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '30.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: {
              label: { color: '#333', fontWeight: 'bold' },
              k: { color: colorK },
              d: { color: colorD },
              j: { color: colorJ },
            },
          },
        },
        {
          text: `{label|OBV}   {obv|OBV:${item.OBV?.toFixed(0) || '--'}}`,
          left: '3%',
          top: '40.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: { label: { color: '#333', fontWeight: 'bold' }, obv: { color: colorOBV } },
          },
        },
        {
          text: `{label|MFI(14)}   {mfi|MFI:${item.MFI?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '50.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: { label: { color: '#333', fontWeight: 'bold' }, mfi: { color: colorMFI } },
          },
        },
        {
          text: `{label|A/D}   {val|AD:${item.AD?.toFixed(0) || '--'}}`,
          left: '3%',
          top: '60.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: { label: { color: '#333', fontWeight: 'bold' }, val: { color: colorAD } },
          },
        },
        {
          text: `{label|BOLL(20,2)}   {mb|MB:${item.BOLL_MB?.toFixed(2) || '--'}}   {ub|UB:${item.BOLL_UB?.toFixed(2) || '--'}}   {lb|LB:${item.BOLL_LB?.toFixed(2) || '--'}}`,
          left: '3%',
          top: '70.5%',
          backgroundColor: bgColor,
          borderRadius: 4,
          padding: [4, 10],
          textStyle: {
            fontSize: 12,
            rich: {
              label: { color: '#333', fontWeight: 'bold' },
              mb: { color: colorBOLL_MB },
              ub: { color: colorBOLL_UP },
              lb: { color: colorBOLL_DN },
            },
          },
        },
      ]
    }

    // ===========================
    // Option A: 主图 (固定不动)
    // ===========================
    const mainOption = {
      title: getMainTitles(data.length - 1),
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' }, showContent: false },
      axisPointer: { link: { xAxisIndex: 'all' } },
      grid: [
        { left: '3%', right: '1%', top: '8%', height: '70%' },
        { left: '3%', right: '1%', top: '80%', height: '16%' },
      ],
      xAxis: [
        {
          type: 'category',
          data: dates,
          scale: true,
          boundaryGap: false,
          axisLine: { onZero: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          axisTick: { show: false },
          gridIndex: 0,
        },
        {
          type: 'category',
          data: dates,
          scale: true,
          boundaryGap: false,
          axisLine: { onZero: false },
          splitLine: { show: false },
          axisLabel: { show: true },
          gridIndex: 1,
        },
      ],
      yAxis: [
        { scale: true, splitArea: { show: true }, gridIndex: 0 },
        {
          scale: true,
          splitNumber: 3,
          axisLabel: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
          gridIndex: 1,
        },
      ],
      dataZoom: [{ type: 'inside', xAxisIndex: [0, 1], start: 80, end: 100 }],
      series: [
        {
          name: '日K',
          type: 'candlestick',
          data: kLineData,
          itemStyle: {
            color: '#ef232a',
            color0: '#14b143',
            borderColor: '#ef232a',
            borderColor0: '#14b143',
          },
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          name: 'EMA5',
          type: 'line',
          data: ema5,
          smooth: true,
          lineStyle: { color: colorEMA5, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          name: 'EMA10',
          type: 'line',
          data: ema10,
          smooth: true,
          lineStyle: { color: colorEMA10, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          name: 'EMA20',
          type: 'line',
          data: ema20,
          smooth: true,
          lineStyle: { color: colorEMA20, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          name: 'EMA55',
          type: 'line',
          data: ema55,
          smooth: true,
          lineStyle: { color: colorEMA55, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        { name: 'VOL', type: 'bar', data: volData, xAxisIndex: 1, yAxisIndex: 1 },
        {
          name: 'VOL MA5',
          type: 'line',
          data: volMa5,
          smooth: true,
          lineStyle: { color: colorEMA5, width: 1 },
          symbol: 'none',
          xAxisIndex: 1,
          yAxisIndex: 1,
        },
        {
          name: 'VOL MA10',
          type: 'line',
          data: volMa10,
          smooth: true,
          lineStyle: { color: colorEMA10, width: 1 },
          symbol: 'none',
          xAxisIndex: 1,
          yAxisIndex: 1,
        },
      ],
    }

    // ===========================
    // Option B: 副图 (可滚动)
    // ===========================
    const subOption = {
      title: getSubTitles(data.length - 1),
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' }, showContent: false },
      axisPointer: { link: { xAxisIndex: 'all' } },
      // 8个指标，高度比例分配
      grid: [
        { left: '3%', right: '1%', top: '2%', height: '8%' },
        { left: '3%', right: '1%', top: '12%', height: '8%' },
        { left: '3%', right: '1%', top: '22%', height: '8%' },
        { left: '3%', right: '1%', top: '32%', height: '8%' },
        { left: '3%', right: '1%', top: '42%', height: '8%' },
        { left: '3%', right: '1%', top: '52%', height: '8%' },
        { left: '3%', right: '1%', top: '62%', height: '8%' },
        { left: '3%', right: '1%', top: '72%', height: '8%' },
      ],
      xAxis: Array(8)
        .fill(0)
        .map((_, i) => ({
          type: 'category',
          data: dates,
          scale: true,
          boundaryGap: false,
          axisLine: { onZero: false },
          splitLine: { show: false },
          axisLabel: { show: false }, // 不显示日期
          axisTick: { show: false },
          gridIndex: i,
        })),
      yAxis: Array(8)
        .fill(0)
        .map((_, i) => ({
          scale: true,
          splitNumber: 2,
          axisLabel: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
          gridIndex: i,
        })),
      dataZoom: [{ type: 'inside', xAxisIndex: [0, 1, 2, 3, 4, 5, 6, 7], start: 80, end: 100 }],
      series: [
        // MACD (Gird 0)
        {
          name: 'MACD',
          type: 'bar',
          data: macd,
          itemStyle: { color: (p: any) => (p.value > 0 ? '#ef232a' : '#14b143') },
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          name: 'DIF',
          type: 'line',
          data: dif,
          lineStyle: { color: colorEMA5, width: 1 },
          symbol: 'none',
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          name: 'DEA',
          type: 'line',
          data: dea,
          lineStyle: { color: colorEMA10, width: 1 },
          symbol: 'none',
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        // ADX (Gird 1)
        {
          name: '+DI',
          type: 'line',
          data: pdi,
          lineStyle: { color: colorPDI, width: 1 },
          symbol: 'none',
          xAxisIndex: 1,
          yAxisIndex: 1,
        },
        {
          name: '-DI',
          type: 'line',
          data: mdi,
          lineStyle: { color: colorMDI, width: 1 },
          symbol: 'none',
          xAxisIndex: 1,
          yAxisIndex: 1,
        },
        {
          name: 'ADX',
          type: 'line',
          data: adx,
          lineStyle: { color: colorADX, width: 2 },
          symbol: 'none',
          xAxisIndex: 1,
          yAxisIndex: 1,
        },
        // RSI (Gird 2)
        {
          name: 'RSI6',
          type: 'line',
          data: rsi6,
          lineStyle: { color: colorRSI6, width: 1 },
          symbol: 'none',
          xAxisIndex: 2,
          yAxisIndex: 2,
        },
        {
          name: 'RSI12',
          type: 'line',
          data: rsi12,
          lineStyle: { color: colorRSI12, width: 1 },
          symbol: 'none',
          xAxisIndex: 2,
          yAxisIndex: 2,
        },
        {
          name: 'RSI24',
          type: 'line',
          data: rsi24,
          lineStyle: { color: colorRSI24, width: 1 },
          symbol: 'none',
          xAxisIndex: 2,
          yAxisIndex: 2,
        },
        // KDJ (Gird 3)
        {
          name: 'K',
          type: 'line',
          data: kVal,
          lineStyle: { color: colorK, width: 1 },
          symbol: 'none',
          xAxisIndex: 3,
          yAxisIndex: 3,
        },
        {
          name: 'D',
          type: 'line',
          data: dVal,
          lineStyle: { color: colorD, width: 1 },
          symbol: 'none',
          xAxisIndex: 3,
          yAxisIndex: 3,
        },
        {
          name: 'J',
          type: 'line',
          data: jVal,
          lineStyle: { color: colorJ, width: 1 },
          symbol: 'none',
          xAxisIndex: 3,
          yAxisIndex: 3,
        },
        // OBV (Gird 4)
        {
          name: 'OBV',
          type: 'line',
          data: obvVal,
          lineStyle: { color: colorOBV, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 4,
          yAxisIndex: 4,
        },
        // ✨ 新增：OBV 背离信号点
        {
          name: '底背离',
          type: 'scatter',
          data: obvBullPoints,
          xAxisIndex: 4,
          yAxisIndex: 4,
          symbol: 'triangle', // 三角形
          symbolSize: 12, // 大小
          itemStyle: { color: '#ef232a' }, // 红色
          z: 10, // 层级高一点，盖在线上
        },

        // ✨ 新增：顶背离标记 (绿色向下三角)
        {
          name: '顶背离',
          type: 'scatter',
          data: obvBearPoints,
          xAxisIndex: 4,
          yAxisIndex: 4,
          symbol: 'triangle',
          symbolRotate: 180, // 旋转180度变成倒三角
          symbolSize: 12,
          itemStyle: { color: '#14b143' }, // 绿色
          z: 10,
        },
        // ✨ 新增 MFI 系列 (Grid 5)
        {
          name: 'MFI',
          type: 'line',
          data: mfi,
          lineStyle: { color: colorMFI, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 5,
          yAxisIndex: 5,
        },
        // 信号点：超买 (Sell) - 绿色倒三角
        {
          name: '超买',
          type: 'scatter',
          data: mfiSellPoints,
          xAxisIndex: 5,
          yAxisIndex: 5,
          symbol: 'triangle',
          symbolRotate: 180,
          symbolSize: 10,
          itemStyle: { color: '#14b143' },
        },
        // 信号点：超卖 (Buy) - 红色正三角
        {
          name: '超卖',
          type: 'scatter',
          data: mfiBuyPoints,
          xAxisIndex: 5,
          yAxisIndex: 5,
          symbol: 'triangle',
          symbolSize: 10,
          itemStyle: { color: '#ef232a' },
        },
        // ✨ 新增 A/D 系列 (Grid 6)
        {
          name: 'A/D',
          type: 'line',
          data: adVal,
          lineStyle: { color: colorAD, width: 1.5 },
          symbol: 'none',
          xAxisIndex: 6,
          yAxisIndex: 6,
        },
        // 底背离
        {
          name: 'AD底背离',
          type: 'scatter',
          data: adBullPoints,
          xAxisIndex: 6,
          yAxisIndex: 6,
          symbol: 'triangle',
          symbolSize: 10,
          itemStyle: { color: '#ef232a' },
        },
        // 顶背离
        {
          name: 'AD顶背离',
          type: 'scatter',
          data: adBearPoints,
          xAxisIndex: 6,
          yAxisIndex: 6,
          symbol: 'triangle',
          symbolRotate: 180,
          symbolSize: 10,
          itemStyle: { color: '#14b143' },
        },
        // ✨ 新增 BOLL 系列 (Grid 7)
        {
          name: 'BOLL_MB',
          type: 'line',
          data: bollMB,
          lineStyle: { color: colorBOLL_MB, width: 1 },
          symbol: 'none',
          xAxisIndex: 7,
          yAxisIndex: 7,
        },
        {
          name: 'BOLL_UB',
          type: 'line',
          data: bollUB,
          lineStyle: { color: colorBOLL_UP, width: 1 },
          symbol: 'none',
          xAxisIndex: 7,
          yAxisIndex: 7,
        },
        {
          name: 'BOLL_LB',
          type: 'line',
          data: bollLB,
          lineStyle: { color: colorBOLL_DN, width: 1 },
          symbol: 'none',
          xAxisIndex: 7,
          yAxisIndex: 7,
        },
      ],
    }

    // ===========================
    // Option C: ✨ 纯滑块图 (Controller)
    // ===========================
    const sliderOption = {
      // 隐藏 Grid，不留边距
      grid: { left: '3%', right: '1%', top: 0, bottom: 0, height: '100%' },

      // 必须有 X 轴才能关联数据，但不显示
      xAxis: {
        type: 'category',
        data: dates,
        show: false, // 隐藏轴线
      },
      yAxis: { show: false }, // 没有 Y 轴

      // ✨ 这里放唯一的 Slider
      dataZoom: [
        {
          type: 'slider',
          xAxisIndex: 0,
          start: 80,
          end: 100,
          top: '5px',
          height: '20px', // 调整滑块位置和高度
          backgroundColor: '#f7f8fa',
          fillerColor: 'rgba(66, 184, 131, 0.1)', // 选中区域颜色
          borderColor: '#ddd',
          handleIcon: 'path://M...', // (可选) 使用默认手柄即可
          textStyle: { color: '#666' },
        },
      ],
    }

    mainChart.setOption(mainOption)
    subChart.setOption(subOption)
    sliderChart.setOption(sliderOption) // ✨
    // 核心把3个图表关联在一起，实现联动
    echarts.connect([mainChart, subChart, sliderChart])

    // 统一事件处理
    const updateTitles = (index: number) => {
      mainChart?.setOption({ title: getMainTitles(index) })
      subChart?.setOption({ title: getSubTitles(index) })
    }

    ;[mainChart, subChart].forEach((c) => {
      c.on('updateAxisPointer', (e: any) => {
        if (e.axesInfo && e.axesInfo[0]) updateTitles(e.axesInfo[0].value)
      })
      c.getZr().on('globalout', () => {
        updateTitles(data.length - 1)
      })
    })
  } catch (err) {
    console.error(err)
  } finally {
    mainChart?.hideLoading()
  }
}

const selectStock = (code: string) => {
  currentCode.value = code
  aiResult.value = null
  nextTick(() => {
    loadChart()
  })
} //这里后面可以添加generateAIReport()，让切换股票时也自动生成报告
const formatPct = (pct: number | undefined | null) => {
  // 使用 == null 可以同时拦截 null 和 undefined
  if (pct == null) return '--%'

  // 或者更严谨的写法：
  // if (pct === undefined || pct === null) return '--%';

  return (pct > 0 ? '+' : '') + pct.toFixed(2) + '%'
}
const getPriceColorClass = (pct: number | undefined | null) => {
  if (pct == null) return ''
  return pct >= 0 ? 'red' : 'green'
}

onMounted(() => {
  fetchWatchlist()
  window.addEventListener('resize', () => {
    mainChart?.resize()
    subChart?.resize()
    sliderChart?.resize()
  })
})
</script>

<template>
  <div class="app-container">
    <header class="navbar">
      <div class="logo-area">
        <img src="/logo.png" alt="Logo" class="logo-img" />
        <span class="brand">TechChart Pro</span>
      </div>
      <div class="search-area">
        <div class="search-box">
          <input
            type="text"
            placeholder="输入股票代码..."
            v-model="searchInput"
            @input="handleSearchInput"
          />
          <div class="search-dropdown" v-if="showSearchResults && searchResults.length > 0">
            <div
              class="search-item"
              v-for="item in searchResults"
              :key="item.ts_code"
              @click="handleSearchResultClick(item)"
            >
              <span class="search-star" :class="{ active: isInWatchlist(item.ts_code) }">★</span>
              <span class="code">{{ item.symbol }}</span
              ><span class="name">{{ item.name }}</span>
            </div>
          </div>
        </div>
      </div>
    </header>

    <div class="main-body">
      <aside class="sidebar-left">
        <div class="list-header">Stock List ({{ watchlist.length }})</div>
        <ul class="stock-ul">
          <li
            v-for="item in watchlist"
            :key="item.ts_code"
            :class="{ active: currentCode === item.ts_code }"
            @click="selectStock(item.ts_code)"
          >
            <div class="star filled" @click.stop="removeFromWatchlist(item.ts_code)">★</div>
            <div class="info-group">
              <div class="name">{{ item.name }}</div>
              <div class="code">{{ item.ts_code }}</div>
            </div>
            <div class="price-group" :class="getPriceColorClass(item.pct)">
              <div class="price">{{ item.price ? item.price.toFixed(2) : '--' }}</div>
              <div class="pct">{{ formatPct(item.pct) }}</div>
            </div>
          </li>
        </ul>
      </aside>

      <div class="content-area">
        <div class="content-grid">
          <main class="card dashboard-center">
            <div v-if="watchlist.length === 0" class="empty-state">
              <div class="empty-icon">🔍</div>
              <div class="empty-text">右上角搜索添加股票</div>
            </div>

            <div v-else class="chart-wrapper">
              <div class="chart-info-bar">数据更新至 {{ latestDate }}</div>
              <div ref="mainChartRef" class="main-chart-box"></div>
              <div class="scroll-container">
                <div ref="subChartRef" class="sub-chart-box"></div>
              </div>
              <div ref="sliderChartRef" class="slider-chart-box"></div>
            </div>
          </main>

          <aside class="card sidebar-right">
            <div v-if="!aiResult" class="ai-initial">
              <div class="ai-icon">🤖</div>
              <div class="ai-desc">基于全量化指标的智能分析</div>
              <button class="btn-generate" @click="generateAIReport" :disabled="isAiLoading">
                {{ isAiLoading ? 'AI 思考中...' : '生成分析报告' }}
              </button>
            </div>

            <div v-else class="ai-result">
              <div class="report-meta-header">
                <div class="meta-left">
                  <h3>{{ currentStockName }}技术分析</h3>
                  <p class="meta-time">
                    分析报告由 AI 生成，生成时间：{{ aiResult.report_time || '刚刚' }}
                  </p>
                </div>
                <div class="meta-right">
                  <button
                    class="btn-icon-refresh"
                    @click="generateAIReport"
                    :disabled="isAiLoading"
                  >
                    {{ isAiLoading ? '...' : '🔄' }}
                  </button>
                </div>
              </div>
              <div class="score-header" :class="scoreColorClass">
                <div class="score-val">{{ aiResult.score }}</div>
                <div class="score-label">{{ aiResult.rating }}</div>
              </div>

              <div class="dimensions-grid">
                <div class="dim-item">
                  <div class="dim-label">趋势</div>
                  <div class="dim-val">{{ aiResult.dimensions.trend.state }}</div>
                </div>
                <div class="dim-item">
                  <div class="dim-label">量能</div>
                  <div class="dim-val">{{ aiResult.dimensions.volume.state }}</div>
                </div>
                <div class="dim-item">
                  <div class="dim-label">动能</div>
                  <div class="dim-val">{{ aiResult.dimensions.momentum.state }}</div>
                </div>
                <div class="dim-item">
                  <div class="dim-label">形态</div>
                  <div class="dim-val">{{ aiResult.dimensions.pattern.state }}</div>
                </div>
              </div>

              <div class="report-content markdown-body" v-html="parsedReport"></div>

              <button class="btn-regenerate" @click="generateAIReport">🔄 刷新报告</button>
            </div>
          </aside>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
$header-height: 60px;
$sidebar-width: 240px;
$right-panel-width: 400px;
$gap-size: 10px;

.app-container {
  display: flex;
  flex-direction: column;
  height: 100vh;
}
.navbar {
  height: $header-height;
  background: white;
  border-bottom: 1px solid #e0e0e0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  flex-shrink: 0;
  z-index: 100;
  .logo-area {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: bold;
    font-size: 18px;
    .logo-img {
      width: 36px; /* 如果觉得图标太大或太小，调整这里 */
      height: 36px;
      border-radius: 6px;
      /* 💡 建议修改：改为 contain，确保图标按比例完整显示，不会被裁剪 */
      object-fit: contain; /* 原来可能是 cover */
    }
  }
  .search-area .search-box {
    position: relative;
    input {
      padding: 8px 12px;
      border: 1px solid #ddd;
      border-radius: 4px;
      width: 250px;
      outline: none;
      &:focus {
        border-color: #42b883;
      }
    }
    .search-dropdown {
      position: absolute;
      top: 100%;
      left: 0;
      right: 0;
      background: white;
      border: 1px solid #eee;
      border-radius: 4px;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
      margin-top: 5px;
      max-height: 300px;
      overflow-y: auto;
      .search-item {
        padding: 10px 12px;
        display: flex;
        align-items: center;
        cursor: pointer;
        &:hover {
          background: #f5f7fa;
        }
        .search-star {
          margin-right: 8px;
          font-size: 14px;
          color: #ccc;
          &.active {
            color: #ffc107;
          }
        }
        .code {
          color: #999;
          width: 70px;
          font-size: 12px;
        }
        .name {
          font-weight: bold;
          flex: 1;
        }
      }
    }
  }
}
.main-body {
  flex: 1;
  display: flex;
  overflow: hidden;
}
.sidebar-left {
  width: $sidebar-width;
  background: white;
  border-right: 1px solid #e0e0e0;
  display: flex;
  flex-direction: column;
  .list-header {
    padding: 16px;
    font-weight: bold;
    color: #666;
    border-bottom: 1px solid #f0f0f0;
  }
  .stock-ul {
    list-style: none;
    padding: 0;
    margin: 0;
    overflow-y: auto;
    li {
      display: flex;
      align-items: center;
      padding: 12px 16px;
      cursor: pointer;
      border-bottom: 1px solid #f9f9f9;
      &:hover {
        background: #f5f7fa;
      }
      &.active {
        background: #e6f7ff;
        border-left: 3px solid #1890ff;
      }
      .star {
        margin-right: 10px;
        font-size: 16px;
        color: #ffc107;
      }
      .info-group {
        flex: 1;
        .name {
          font-weight: bold;
          font-size: 14px;
        }
        .code {
          font-size: 12px;
          color: #999;
        }
      }
      .price-group {
        text-align: right;
        .price {
          font-weight: bold;
        }
        .pct {
          font-size: 12px;
        }
        &.red {
          color: #f5222d;
        }
        &.green {
          color: #52c41a;
        }
      }
    }
  }
}
.content-area {
  flex: 1;
  background-color: #f0f2f5;
  padding: $gap-size $gap-size 0 $gap-size;
  overflow: hidden;
  .content-grid {
    height: 100%;
    display: grid;
    grid-template-columns: 1fr $right-panel-width;
    gap: $gap-size;
  }
}
.card {
  background: white;
  border-radius: 4px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* ✨ 样式修改：物理隔离 */
.dashboard-center {
  padding: 0;
  .empty-state {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    color: #ccc;
    .empty-icon {
      font-size: 48px;
      margin-bottom: 20px;
    }
    .empty-text {
      font-size: 18px;
      font-weight: bold;
    }
  }

  .chart-wrapper {
    flex: 1;
    display: flex;
    flex-direction: column;
    height: 100%;
    overflow: hidden;
    .chart-info-bar {
      padding: 10px 20px;
      background: #fff;
      flex-shrink: 0;
      font-size: 12px;
      color: #666;
    }

    /* 主图：固定不滚动 (flex-shrink: 0) */
    .main-chart-box {
      flex: 1;
      width: 100%;
      height: 33vh;
      background: #fff;
      border-bottom: 1px solid #f0f0f0;
      flex-shrink: 0;
      position: sticky; /* 确保吸顶逻辑还在 */
      top: 0;
      z-index: 20;
    }

    /* 副图：在容器内滚动 */
    .scroll-container {
      flex: 1;
      overflow-y: auto;
      overflow-x: hidden;
      position: relative;
      background: #fff;
      /* 4个指标，每个150px = 600px */
      .sub-chart-box {
        width: 100%;
        height: 800px;
        background: #fff;
        padding-bottom: 20px;
      }
    }
  }
  /* ✨ 新增：滑块容器样式 */
  .slider-chart-box {
    width: 100%;
    height: 40px; /* 给滑块留的高度 */
    background: #fff;
    /*border-top: 1px solid #eee;/* 分隔线 */
    flex-shrink: 0; /* 固定高度，不许压缩 */
    z-index: 30;
    margin-bottom: 8px;
  }
}

/* ✨ 新增右侧AI面板样式 */
.sidebar-right {
  overflow-y: auto; /* 允许内容过长时滚动 */

  .ai-initial {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 20px;
    .ai-icon {
      font-size: 48px;
      margin-bottom: 15px;
    }
    .ai-desc {
      color: #666;
      margin-bottom: 20px;
      text-align: center;
    }
    .btn-generate {
      background: #333;
      color: white;
      border: none;
      padding: 10px 24px;
      border-radius: 20px;
      cursor: pointer;
      font-size: 14px;
      transition: all 0.2s;
      &:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
      }
      &:disabled {
        background: #ccc;
        cursor: wait;
        transform: none;
      }
    }
  }

  .ai-result {
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 15px;
    /* ✨ 新增：报告头部样式 */
    .report-meta-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      padding-bottom: 15px;
      border-bottom: 1px solid #eee;
      margin-bottom: 5px;

      .meta-left {
        h3 {
          margin: 0 0 5px 0;
          font-size: 18px;
          color: #333;
        }
        .meta-time {
          margin: 0;
          font-size: 12px;
          color: #999;
        }
      }

      .btn-icon-refresh {
        background: #f5f7fa;
        border: 1px solid #ddd;
        color: #666;
        padding: 6px 12px;
        border-radius: 4px;
        cursor: pointer;
        font-size: 13px;
        transition: all 0.2s;

        &:hover {
          background: #e6f7ff;
          color: #1890ff;
          border-color: #1890ff;
        }
        &:disabled {
          cursor: wait;
          opacity: 0.6;
        }
      }
    }

    .score-header {
      padding: 20px;
      border-radius: 8px;
      color: white;
      text-align: center;
      &.bg-red {
        background: linear-gradient(135deg, #ff7875, #f5222d);
      }
      &.bg-green {
        background: linear-gradient(135deg, #95de64, #52c41a);
      }
      &.bg-grey {
        background: linear-gradient(135deg, #d9d9d9, #8c8c8c);
      }
      .score-val {
        font-size: 36px;
        font-weight: bold;
      }
      .score-label {
        font-size: 14px;
        opacity: 0.9;
      }
    }

    .dimensions-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr)); //使用 minmax(0, 1fr) 强制平分，无视内容宽度
      gap: 10px;
      .dim-item {
        background: #f9f9f9;
        padding: 10px;
        border-radius: 6px;
        text-align: center;
        display: flex;
        flex-direction: column;
        justify-content: center;
        .dim-label {
          font-size: 12px;
          color: #999;
          margin-bottom: 4px;
        }
        .dim-val {
          font-size: 13px;
          font-weight: bold;
          color: #333;
          white-space: normal;
          line-height: 1.4;
          overflow: hidden;
          text-overflow: ellipsis;
        }
      }
    }

    .report-content {
      font-size: 14px;
      line-height: 1.6;
      color: #333;
      :deep(h3) {
        font-size: 16px;
        margin: 15px 0 8px;
        color: #000;
        border-left: 3px solid #42b883;
        padding-left: 8px;
      }
      :deep(p) {
        margin-bottom: 10px;
      }
      :deep(strong) {
        color: #42b883;
      }
      :deep(ul) {
        padding-left: 20px;
        margin-bottom: 10px;
      }
    }

    .btn-regenerate {
      width: 100%;
      padding: 8px;
      border: 1px solid #ddd;
      background: white;
      color: #666;
      border-radius: 4px;
      cursor: pointer;
      margin-top: 10px;
      &:hover {
        background: #f5f7fa;
      }
    }
  }
}
</style>
