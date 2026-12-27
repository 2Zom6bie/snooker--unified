/** 国家级/地区名称归一化：港澳台统一为中国香港 / 中国澳门 / 中国台湾，并汉化常见英文国名 */
export function cnNat(n) {
  if (!n) return '—'
  const s = String(n).trim()
  if (/\b(hong\s*kong|hongkong)\b/i.test(s)) return '中国香港'
  if (/macau|macao/i.test(s)) return '中国澳门'
  if (/taiwan/i.test(s)) return '中国台湾'
  const hit = NAT_CN[s.toLowerCase()]
  if (hit) return hit
  // 未命中映射（中文名或未知地区）原样返回
  return s
}

// 常见英文国家/地区全称 -> 中文
const NAT_CN = {
  england: '英格兰', scotland: '苏格兰', wales: '威尔士', 'northern ireland': '北爱尔兰',
  ireland: '爱尔兰', 'republic of ireland': '爱尔兰', china: '中国', 'hong kong': '中国香港',
  australia: '澳大利亚', belgium: '比利时', brazil: '巴西', canada: '加拿大', cyprus: '塞浦路斯',
  egypt: '埃及', finland: '芬兰', france: '法国', germany: '德国', india: '印度', iran: '伊朗',
  israel: '以色列', italy: '意大利', japan: '日本', latvia: '拉脱维亚', lithuania: '立陶宛',
  malaysia: '马来西亚', malta: '马耳他', netherlands: '荷兰', norway: '挪威', 'new zealand': '新西兰',
  pakistan: '巴基斯坦', poland: '波兰', portugal: '葡萄牙', romania: '罗马尼亚', 'south africa': '南非',
  russia: '俄罗斯', switzerland: '瑞士', slovakia: '斯洛伐克', sweden: '瑞典', thailand: '泰国',
  turkey: '土耳其', ukraine: '乌克兰', 'united states': '美国', usa: '美国', 'united arab emirates': '阿联酋',
  qatar: '卡塔尔', 'saudi arabia': '沙特阿拉伯', singapore: '新加坡', 'south korea': '韩国', korea: '韩国',
  austria: '奥地利', bulgaria: '保加利亚', czechia: '捷克', 'czech republic': '捷克', denmark: '丹麦',
  spain: '西班牙', estonia: '爱沙尼亚', greece: '希腊', hungary: '匈牙利', iceland: '冰岛',
  luxembourg: '卢森堡', moldova: '摩尔多瓦', morocco: '摩洛哥', tunisia: '突尼斯', nigeria: '尼日利亚',
  argentina: '阿根廷', chile: '智利', colombia: '哥伦比亚', mexico: '墨西哥', peru: '秘鲁', uruguay: '乌拉圭',
  belarus: '白俄罗斯', croatia: '克罗地亚', serbia: '塞尔维亚', slovenia: '斯洛文尼亚',
}

// 常见赛事英文名 -> 中文名（球员夺冠轨迹、赛事列表里统一显示中文）
const EVENT_CN = {
  'World Championship': '世界锦标赛',
  'UK Championship': '英国锦标赛',
  'Masters': '大师赛',
  'China Open': '中国公开赛',
  'Shanghai Masters': '上海大师赛',
  'German Masters': '德国大师赛',
  'Welsh Open': '威尔士公开赛',
  'Scottish Open': '苏格兰公开赛',
  'English Open': '英格兰公开赛',
  'British Open': '英国公开赛',
  'Northern Ireland Open': '北爱尔兰公开赛',
  'Irish Masters': '爱尔兰大师赛',
  'European Masters': '欧洲大师赛',
  'International Championship': '国际锦标赛',
  'Players Championship': '球员锦标赛',
  'Tour Championship': '巡回锦标赛',
  'Champion of Champions': '冠中冠',
  'Championship League': '冠军联赛',
  'World Grand Prix': '世界大奖赛',
  'World Open': '世界公开赛',
  'Riyadh Season Championship': '利雅得赛季锦标赛',
  'Saudi Arabia Masters': '沙特阿拉伯大师赛',
  'Wuhan Open': '武汉公开赛',
  'Shenzhen Open': '深圳公开赛',
  "Xi'an Grand Prix": '西安大奖赛',
  'Snooker Shoot Out': '斯诺克单局限时赛',
  'Hong Kong Masters': '香港大师赛',
  'Gibraltar Open': '直布罗陀公开赛',
  'Paul Hunter Classic': '保罗·亨特经典赛',
  'WST Classic': 'WST 经典赛',
  'Premier League': '超级联赛',
  'European League': '欧洲联赛',
  'Champions Cup': '冠军杯',
  'Charity Challenge': '慈善挑战赛',
  'Superstar International': '超级明星国际赛',
  'Pink Ribbon': '粉红丝带赛',
  '6-Reds World Championship': '六红球世锦赛',
  'General Cup': '将军杯',
  'Malta Cup': '马耳他杯',
  'Malta Grand Prix': '马耳他大奖赛',
  'Thailand Masters': '泰国大师赛',
  'Australian Goldfields Open': '澳大利亚公开赛',
  'Australian Masters': '澳大利亚大师赛',
  'Dubai Classic': '迪拜经典赛',
  'Grand Prix': '大奖赛',
  'Regal Scottish': '苏格兰皇家赛',
  'Strachan Open': '斯特拉坎公开赛',
  'Wuxi Classic': '无锡精英赛',
  'China Championship': '中国锦标赛',
  'Indian Open': '印度公开赛',
  'Turkish Masters': '土耳其大师赛',
  'Qatar Classic': '卡塔尔经典赛',
  'Bahrain Championship': '巴林锦标赛',
  'Belgian Open': '比利时公开赛',
  'Brazil Masters': '巴西大师赛',
  'Bluebell Wood Open': '蓝铃木公开赛',
  'Kitchen Sink Open': '厨槽公开赛',
}

// 常见冠名商 / 营销词（WST 官方赛事名前缀，归一化时剔除）
const SPONSOR_WORDS = [
  'betvictor', 'sportsbet.io', 'sportsbet', 'leasing options', 'leasing',
  'victorian plumbing', 'halo', 'machineseeker', 'taom', 'riyadh season',
  "johnstone's paint", 'johnstones paint', 'betfred', 'daikin', 'dai hat',
]

// 关键词 -> 中文赛事名（用于长名模糊识别；顺序：长词在前，避免 "Masters" 抢先匹配 "UK Championship" 之类）
const EVENT_KEYWORDS = [
  ['world championship', '世界锦标赛'],
  ['uk championship', '英国锦标赛'],
  ['international championship', '国际锦标赛'],
  ['champion of champions', '冠中冠'],
  ['championship league', '冠军联赛'],
  ['players championship', '球员锦标赛'],
  ['tour championship', '巡回锦标赛'],
  ['world grand prix', '世界大奖赛'],
  ['shanghai masters', '上海大师赛'],
  ['german masters', '德国大师赛'],
  ['welsh open', '威尔士公开赛'],
  ['scottish open', '苏格兰公开赛'],
  ['english open', '英格兰公开赛'],
  ['northern ireland open', '北爱尔兰公开赛'],
  ['british open', '英国公开赛'],
  ['wuhan open', '武汉公开赛'],
  ['shenzhen open', '深圳公开赛'],
  ['xi\'an grand prix', '西安大奖赛'],
  ['saudi arabia masters', '沙特阿拉伯大师赛'],
  ['riyadh season', '利雅得赛季锦标赛'],
  ['snooker shoot out', '斯诺克单局限时赛'],
  ['shoot out', '单局限时赛'],
  ['world open', '世界公开赛'],
  ['china open', '中国公开赛'],
  ['irish masters', '爱尔兰大师赛'],
  ['european masters', '欧洲大师赛'],
  ['thailand masters', '泰国大师赛'],
  ['turkish masters', '土耳其大师赛'],
  ['hong kong masters', '中国香港大师赛'],
  ['masters', '大师赛'],
]

/** 归一化赛事名：去赞助商 / 年份 / Qualifiers / 括号 / 标点，折叠空格 */
function normEvent(s) {
  let x = String(s || '').toLowerCase()
  x = x.replace(/\s*\([^)]*\)/g, ' ')
  for (const sp of SPONSOR_WORDS) x = x.split(sp).join(' ')
  x = x.replace(/\b20\d\d\b/g, ' ')
  x = x.replace(/\b(qualifiers?|group\s*\w+|stage\s*\w+|week\s*\d+)\b/g, ' ')
  x = x.replace(/[^a-z0-9' ]/g, ' ')
  return x.replace(/\s+/g, ' ').trim()
}

/** 赛事英文名 -> 中文名（精确表优先，其次归一化关键词匹配，无对照回退原名） */
export function cnEvent(name) {
  if (!name) return '—'
  const s = String(name).trim()
  if (EVENT_CN[s]) return EVENT_CN[s]
  const noParen = s.replace(/\s*\(.*\)$/, '')
  if (EVENT_CN[noParen]) return EVENT_CN[noParen]
  const n = normEvent(s)
  const suffix = /\bqualifiers?\b/.test(s.toLowerCase()) ? '资格赛' : ''
  // 精确表也用归一化键再查一遍
  for (const [en, zh] of Object.entries(EVENT_CN)) {
    if (normEvent(en) === n && n) return zh + suffix
  }
  // 关键词包含匹配（取最长关键词，避免 Masters 抢匹配）
  for (const [kw, zh] of EVENT_KEYWORDS) {
    if (n.includes(kw)) return zh + suffix
  }
  return s
}

/** 举办地归一化：把 Hong Kong / Macau / Taiwan 统一成中国香港 / 中国澳门 / 中国台湾 */
export function cnVenue(v) {
  return cnNat(v)
}

/** 金额简写：1234567 -> £1.23M */
export function fmtShort(v) {
  if (!v) return '—'
  if (v >= 1e6) return '£' + (v / 1e6).toFixed(2) + 'M'
  return '£' + Math.round(v / 1000) + 'k'
}

/** 金额完整精确显示：1234567 -> £1,234,567（保留英镑符号，不做千/百万缩写） */
export function fmtExact(v) {
  if (v === null || v === undefined || v === '') return '—'
  const n = Number(v)
  if (!Number.isFinite(n)) return String(v)
  return '£' + n.toLocaleString('en-GB', { maximumFractionDigits: 0 })
}

// WST 排名接口的国家/地区代码 -> 中文
const CC_CN = {
  CHN: '中国', ENG: '英格兰', SCO: '苏格兰', SCT: '苏格兰', WAL: '威尔士', NIR: '北爱尔兰',
  IRL: '爱尔兰', AUS: '澳大利亚', BEL: '比利时', BRA: '巴西', CAN: '加拿大', CYP: '塞浦路斯',
  EGY: '埃及', FIN: '芬兰', FRA: '法国', GER: '德国', HKG: '中国香港', IND: '印度', IRN: '伊朗',
  ISR: '以色列', ITA: '意大利', JPN: '日本', LAT: '拉脱维亚', LTU: '立陶宛', MAS: '马来西亚',
  MLT: '马耳他', NED: '荷兰', NOR: '挪威', NZL: '新西兰', PAK: '巴基斯坦', POL: '波兰',
  POR: '葡萄牙', ROU: '罗马尼亚', RSA: '南非', RUS: '俄罗斯', SUI: '瑞士', SVK: '斯洛伐克',
  SWE: '瑞典', THA: '泰国', TUR: '土耳其', UKR: '乌克兰', USA: '美国', UAE: '阿联酋',
  QAT: '卡塔尔', KSA: '沙特阿拉伯', SGP: '新加坡', KOR: '韩国', AUT: '奥地利', BUL: '保加利亚',
  CZE: '捷克', DEN: '丹麦', ESP: '西班牙', EST: '爱沙尼亚', GRE: '希腊', HUN: '匈牙利',
  ISL: '冰岛', LUX: '卢森堡', MDA: '摩尔多瓦', MAR: '摩洛哥', TUN: '突尼斯', NGA: '尼日利亚',
  ARG: '阿根廷', CHI: '智利', COL: '哥伦比亚', MEX: '墨西哥', PER: '秘鲁', URU: '乌拉圭',
  BLR: '白俄罗斯', HRV: '克罗地亚', SRB: '塞尔维亚', SVN: '斯洛文尼亚', MKD: '北马其顿',
}

/** 国家/地区代码(如 CHN) / 全称 -> 中文，无法识别时回退原值 */
export function cnCc(code) {
  if (!code) return '—'
  return CC_CN[String(code).trim().toUpperCase()] || cnNat(code) || code
}

