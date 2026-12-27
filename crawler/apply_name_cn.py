# -*- coding: utf-8 -*-
"""
为主要球员写入中文名（player.name_cn）。

仅覆盖常见职业球员（含历史名将与中国军团），其余保持为空由前端回退显示英文名。
可反复执行（幂等覆盖）。

用法：在 WSL 内运行  python apply_name_cn.py
"""
import pymysql

# 英文名 -> 中文名
CN = {
    # ---------- 现役顶尖 ----------
    "Ronnie O'Sullivan": "罗尼·奥沙利文",
    "Stephen Hendry": "斯蒂芬·亨得利",
    "John Higgins": "约翰·希金斯",
    "Judd Trump": "贾德·特鲁姆普",
    "Mark Williams": "马克·威廉姆斯",
    "Mark Selby": "马克·塞尔比",
    "Neil Robertson": "尼尔·罗伯逊",
    "Shaun Murphy": "肖恩·墨菲",
    "Mark Allen": "马克·艾伦",
    "Kyren Wilson": "凯伦·威尔逊",
    "Ding Junhui": "丁俊晖",
    "Barry Hawkins": "巴里·霍金斯",
    "Stuart Bingham": "斯图尔特·宾汉姆",
    "Ali Carter": "阿里·卡特",
    "Stephen Maguire": "斯蒂芬·马奎尔",
    "Ryan Day": "瑞恩·戴",
    "Luca Brecel": "卢卡·布雷切尔",
    "Gary Wilson": "加里·威尔逊",
    "Jack Lisowski": "杰克·利索夫斯基",
    "Anthony McGill": "安东尼·麦克吉尔",
    "Joe Perry": "乔·佩里",
    "David Gilbert": "大卫·吉尔伯特",
    "Hossein Vafaei": "侯赛因·瓦菲",
    "Noppon Saengkham": "诺蓬·桑坎",
    "Thepchaiya Un-Nooh": "塔猜亚·乌诺",
    "Robert Milkins": "罗伯特·米尔金斯",
    "Chris Wakelin": "克里斯·韦克林",
    "Matthew Selt": "马修·塞尔特",
    "Tom Ford": "汤姆·福特",
    "Ricky Walden": "里奇·沃顿",
    "Jak Jones": "杰克·琼斯",
    "Jordan Brown": "乔丹·布朗",
    "Joe O'Connor": "乔·奥康纳",
    "Ben Woollaston": "本·沃拉斯顿",
    "Elliot Slessor": "埃利奥特·斯莱瑟",
    "Sam Craigie": "山姆·克雷吉",
    "Scott Donaldson": "斯科特·唐纳森",
    "Daniel Wells": "丹尼尔·威尔斯",
    "Robbie Williams": "罗比·威廉姆斯",
    "Jamie Jones": "杰米·琼斯",
    "Michael White": "迈克尔·怀特",
    "Martin Gould": "马丁·古尔德",
    "Michael Holt": "迈克尔·霍尔特",
    "Mark Davis": "马克·戴维斯",
    "Andrew Higginson": "安德鲁·希金森",
    "Liam Highfield": "利亚姆·海菲尔德",
    "Stuart Carrington": "斯图尔特·卡林顿",
    "Mark Joyce": "马克·乔伊斯",
    "Mark King": "马克·金",
    "Dominic Dale": "多米尼克·戴尔",
    "Jimmy Robertson": "吉米·罗伯逊",
    "Anthony Hamilton": "安东尼·汉密尔顿",
    "Alfie Burden": "阿尔菲·伯登",
    "Andy Hicks": "安迪·希克斯",
    "Barry Pinches": "巴里·平奇斯",
    "Rod Lawler": "罗德·劳勒",
    "Gerard Greene": "杰拉德·格林",
    "Kurt Maflin": "库尔特·马夫林",
    "Michael Georgiou": "迈克尔·乔治乌",
    "Jamie Cope": "杰米·柯普",
    "Jamie Burnett": "杰米·伯内特",
    "Ian McCulloch": "伊恩·麦卡洛克",
    "Darren Morgan": "达伦·摩根",
    "Joe Swail": "乔·斯威尔",
    "Matthew Stevens": "马修·史蒂文斯",
    "Graeme Dott": "格雷姆·多特",
    "Fergal O'Brien": "弗加尔·奥布莱恩",
    "Ken Doherty": "肯·多赫蒂",
    "Peter Ebdon": "彼得·艾伯顿",
    "John Parrott": "约翰·帕洛特",
    "Alan McManus": "阿兰·麦克马努斯",
    "Stephen Lee": "斯蒂芬·李",
    "Paul Hunter": "保罗·亨特",
    "Jimmy White": "吉米·怀特",
    "Steve Davis": "史蒂夫·戴维斯",

    # ---------- 历史名将 ----------
    "Ray Reardon": "雷·里尔顿",
    "Alex Higgins": "亚历克斯·希金斯",
    "John Spencer": "约翰·斯宾塞",
    "Fred Davis": "弗雷德·戴维斯",
    "John Pulman": "约翰·普尔曼",
    "Terry Griffiths": "特里·格里菲斯",
    "Cliff Thorburn": "克里夫·索本",
    "Dennis Taylor": "丹尼斯·泰勒",
    "Doug Mountjoy": "道格·蒙特乔伊",
    "Perrie Mans": "佩里·曼斯",
    "Joe Johnson": "乔·约翰逊",
    "John Virgo": "约翰·维尔戈",
    "Patsy Fagan": "帕齐·费根",
    "Tony Knowles": "托尼·诺尔斯",
    "Neal Foulds": "尼尔·福尔兹",
    "Mike Hallett": "迈克·哈利特",
    "Willie Thorne": "威利·索恩",
    "Tony Meo": "托尼·米奥",
    "Silvino Francisco": "席尔维诺·弗朗西斯科",
    "Bob Chaperon": "鲍勃·查佩隆",
    "James Wattana": "詹姆斯·瓦塔纳",
    "Dave Harold": "戴夫·哈罗德",
    "David Gray": "大卫·格雷",
    "Chris Small": "克里斯·斯莫尔",
    "Nigel Bond": "奈杰尔·邦德",
    "Steve James": "史蒂夫·詹姆斯",
    "Tony Jones": "托尼·琼斯",
    "Marco Fu": "傅家俊",

    # ---------- 中国军团 ----------
    "Zhao Xintong": "赵心童",
    "Yan Bingtao": "颜丙涛",
    "Wu Yize": "吴宜泽",
    "Xiao Guodong": "肖国栋",
    "Zhang Anda": "张安达",
    "Peifan Lei": "雷佩凡",
    "Fan Zhengyi": "范争一",
    "Liang Wenbo": "梁文博",
    "Chang Bingyu": "常冰玉",
    "Zhou Yuelong": "周跃龙",
    "Lyu Haotian": "吕昊天",
    "Yuan Sijun": "袁思俊",
    "Tian Pengfei": "田鹏飞",
    "Li Hang": "李行",
    "Pang Junxu": "庞俊旭",
    "Si Jiahui": "斯佳辉",
    "Cao Yupeng": "曹宇鹏",
    "Gao Yang": "高阳",
    "Chen Feilong": "陈飞龙",
    "Long Zehuang": "龙泽煌",
    "Xing Zihao": "邢子豪",
    "Liu Hongyu": "刘宏宇",
    "Jiang Jun": "江俊",
    "Huang Jiahao": "黄佳浩",
    "Ma Hailong": "马海龙",
    "Wang Yuchen": "王雨晨",
    "Gong Chenzhi": "巩晨智",
    "He Guoqiang": "何国强",
    "Luo Honghao": "罗弘昊",
    "Xu Si": "徐思",
    "Liu Hongyu": "刘宏宇",
}


def main():
    conn = pymysql.connect(host="127.0.0.1", user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4")
    cur = conn.cursor()

    hit = 0
    for en, cn in CN.items():
        cur.execute("UPDATE player SET name_cn=%s WHERE name_en=%s", (cn, en))
        hit += cur.rowcount
    conn.commit()

    print(f"映射表条目：{len(CN)}")
    print(f"实际写入/更新：{hit} 名球员")

    cur.execute("SELECT COUNT(*) FROM player WHERE name_cn IS NOT NULL AND name_cn<>''")
    print("库中已有中文名的球员：", cur.fetchone()[0])

    cur.execute("""SELECT name_en, name_cn FROM player
                   WHERE name_cn IS NOT NULL AND name_cn<>''
                   ORDER BY ranking_titles DESC LIMIT 12""")
    print("\n样例（按排名赛冠军）：")
    for en, cn in cur.fetchall():
        print(f"  {en:24s} -> {cn}")
    conn.close()


if __name__ == "__main__":
    main()
