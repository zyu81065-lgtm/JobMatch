// Presentation only. Database keys and source quotations retain their original values.
const englishLabels = {
  "万宁":"Wanning", "三亚":"Sanya", "上海":"Shanghai", "东方":"Dongfang", "中卫":"Zhongwei",
  "临汾":"Linfen", "临沂":"Linyi", "临高县":"Lingao County", "丹东":"Dandong", "乌鲁木齐":"Urumqi",
  "乐东黎族自治县":"Ledong Li Autonomous County", "五家渠":"Wujiaqu", "伊犁哈萨克自治州":"Ili Kazakh Autonomous Prefecture",
  "佛山":"Foshan", "保亭黎族苗族自治县":"Baoting Li and Miao Autonomous County", "儋州":"Danzhou",
  "克孜勒苏柯尔克孜自治州":"Kizilsu Kyrgyz Autonomous Prefecture", "克拉玛依":"Karamay", "六盘水":"Liupanshui",
  "兰州":"Lanzhou", "北京":"Beijing", "北屯":"Beitun", "南京":"Nanjing", "南宁":"Nanning", "南昌":"Nanchang",
  "南阳":"Nanyang", "博尔塔拉蒙古自治州":"Bortala Mongol Autonomous Prefecture", "合肥":"Hefei", "吐鲁番":"Turpan",
  "吕梁":"Lüliang", "吴忠":"Wuzhong", "和田地区":"Hotan Prefecture", "咸阳":"Xianyang", "哈密":"Hami", "哈尔滨":"Harbin",
  "喀什地区":"Kashgar Prefecture", "固原":"Guyuan", "塔城地区":"Tacheng Prefecture", "大同":"Datong", "大连":"Dalian",
  "天津":"Tianjin", "太原":"Taiyuan", "安顺":"Anshun", "定安县":"Ding'an County", "屯昌县":"Tunchang County",
  "巴音郭楞蒙古自治州":"Bayingolin Mongol Autonomous Prefecture", "广州":"Guangzhou", "徐州":"Xuzhou", "忻州":"Xinzhou",
  "成都":"Chengdu", "扬州":"Yangzhou", "抚顺":"Fushun", "拉萨":"Lhasa", "文昌":"Wenchang",
  "昌吉回族自治州":"Changji Hui Autonomous Prefecture", "昌江黎族自治县":"Changjiang Li Autonomous County",
  "晋中":"Jinzhong", "晋城":"Jincheng", "朔州":"Shuozhou", "朝阳":"Chaoyang", "本溪":"Benxi", "杭州":"Hangzhou",
  "武汉":"Wuhan", "毕节":"Bijie", "江门":"Jiangmen", "沈阳":"Shenyang", "洛阳":"Luoyang", "济南":"Jinan", "海口":"Haikou",
  "海西蒙古族藏族自治州":"Haixi Mongol and Tibetan Autonomous Prefecture", "深圳":"Shenzhen", "澄迈县":"Chengmai County",
  "澳门":"Macao", "珠海":"Zhuhai", "琼中黎族苗族自治县":"Qiongzhong Li and Miao Autonomous County", "琼海":"Qionghai",
  "白山":"Baishan", "盘锦":"Panjin", "石嘴山":"Shizuishan", "石家庄":"Shijiazhuang", "聊城":"Liaocheng", "苏州":"Suzhou",
  "营口":"Yingkou", "葫芦岛":"Huludao", "西宁":"Xining", "西安":"Xi'an", "贵阳":"Guiyang", "辽阳":"Liaoyang",
  "达州":"Dazhou", "运城":"Yuncheng", "遵义":"Zunyi", "郑州":"Zhengzhou", "重庆":"Chongqing", "金昌":"Jinchang",
  "铁岭":"Tieling", "铜仁":"Tongren", "银川":"Yinchuan", "锦州":"Jinzhou", "长春":"Changchun", "长沙":"Changsha",
  "长治":"Changzhi", "阜新":"Fuxin", "阳泉":"Yangquan", "阿克苏地区":"Aksu Prefecture", "阿勒泰地区":"Altay Prefecture",
  "阿坝藏族羌族自治州":"Aba Tibetan and Qiang Autonomous Prefecture", "阿拉尔":"Aral",
  "陵水黎族自治县":"Lingshui Li Autonomous County", "鞍山":"Anshan", "韶关":"Shaoguan", "香港":"Hong Kong",
  "黔东南苗族侗族自治州":"Qiandongnan Miao and Dong Autonomous Prefecture",
  "黔南布依族苗族自治州":"Qiannan Bouyei and Miao Autonomous Prefecture",
  "黔西南布依族苗族自治州":"Qianxinan Bouyei and Miao Autonomous Prefecture", "龙岩":"Longyan",
  "福州":"Fuzhou", "昆明":"Kunming", "呼和浩特":"Hohhot",
  "财务分析":"Financial analysis", "数据分析":"Data analysis", "项目管理":"Project management", "机械制图":"Mechanical drafting",
  "公文写作":"Official correspondence", "平面设计":"Graphic design", "视频剪辑":"Video editing",
  "小学":"Primary school", "初中":"Junior secondary school", "高中":"Senior secondary school", "大专":"Associate degree",
  "本科":"Bachelor's degree", "硕士":"Master's degree", "博士":"Doctorate", "月":"month", "小时":"hour",
  "兼职":"Part-time", "全职":"Full-time", "实习":"Internship", "兼职导师":"Part-time instructor", "兼职领队":"Part-time tour leader",
  "常规薪资":"Standard pay", "基本薪资":"Base pay", "救生员·持有沙滩救生章":"Lifeguard with beach qualification",
  "救生员·持有泳池救生章":"Lifeguard with pool qualification", "救生员·持有泳池救生章及沙滩救生章":"Lifeguard with pool and beach qualifications",
  "救生员·泳池":"Pool lifeguard", "救生员·泳滩/水上活动中心":"Beach or water sports centre lifeguard",
  "事业单位":"Public institution", "公务员":"Civil service", "就业见习":"Work placement", "校园招聘":"Campus recruitment",
  "政府非公务员职位":"Non-civil-service government position", "社会招聘":"Open recruitment",
  "招聘状态未核实":"Hiring status unverified", "已取消":"Cancelled", "已过所列截止日":"Deadline passed",
  "若干":"Several", "按需":"As needed", "不限":"No fixed limit", "待核":"Unconfirmed", "无固定截止":"No fixed deadline",
  "岗位原记录":"Original posting", "人数核减公告":"Vacancy reduction notice", "笔试科目公告":"Written exam notice",
  "取消公告":"Cancellation notice", "区县":"District or county", "省份":"Province", "用工形式":"Employment type",
  "附件":"Attachment", "合适":"Good fit", "不合适":"Poor fit", "requirements_raw":"Requirements", "duties_raw":"Duties",
  "原岗位薪资文字":"Pay statement in the original posting", "原表列 最低月薪":"Minimum monthly salary column",
  "原表列 薪酬范围（元/月）":"Monthly pay range column (yuan)", "原表列 岗位年薪(万元)":"Annual pay column (10,000 yuan)",
  "原表列 月度薪酬范围":"Monthly pay range column", "原表列 薪酬待遇/年":"Annual compensation column",
  "原表列 年薪":"Annual salary column", "原表列 薪金類型":"Pay type column",
  "原接口 sc.entrypay 与 sc.ccym/ccyh/ccyd 港币字段":"Source API pay amount and HKD fields",
  "岗位关联的原计划公告、原页表格与逐岗转录（澳门元/小时）":"Pay transcribed from the programme notice and table (MOP per hour)"
};

function labelFor(value) {
  return Object.prototype.hasOwnProperty.call(englishLabels, value) ? englishLabels[value] : value;
}

function cityNames(names) {
  return names && names.split("、").map(labelFor).join(", ");
}

function employerLabel(name) {
  return name && name.replace(/^招录分组：/, "Recruitment group: ").replace(/^来源单位栏：/, "Employer as listed: ");
}
