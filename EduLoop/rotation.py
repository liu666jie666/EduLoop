"""Reproducible supplementary practice. IDs depend on content, never list offsets."""
import hashlib
from collections import Counter
from fractions import Fraction
from variants import proposal
from rules import DAY

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def maths(k):
    if k=='xc-025':
        for n in range(4,28):
            yield f'阅读节有 {25*n} 人参加，其中 24% 是六年级学生。六年级有几人？',str(6*n),'总数乘比例。','number',1
            yield f'社团今年有 {12*n} 人，比去年多 20%。去年有几人？',str(10*n),'增加后的数量除以 120%。','number',2
        return
    if k=='xc-046':
        d='东南西北'
        for i in range(4):
            for j in (1,2,3):
                for side,sign in [('右',1),('左',-1)]:
                    yield (f'面朝{d[i]}，连续向{side}转 {j} 次，每次直角。最后面朝哪里？只写一个字。',
                           d[(i+j*sign)%4],'画出方向，每次转动四分之一圈。','word',1 if j==1 else 2)
        return
    seen=set()
    for i in range(350):
        q=proposal(dict(node=k,id='family-practice-'+k),i,'基础' if i%2==0 else '迁移')
        text,answer=q['text'],q['answer']
        if k=='xc-029' and '相遇' in text:
            speed=3+i%9
            time=2+i%5
            text=f'甲乙两地相距 {speed*3*time} 千米，两辆车同时相向出发，时速分别为 {speed} 和 {speed*2} 千米，几小时后相遇？'
            answer=str(time)
        if k=='xc-009' and '化成小数' in text:
            text=text.replace('化成小数','写成小数')
            answer=str(float(Fraction(answer)))
        if text in seen:continue
        seen.add(text)
        yield text,answer,q['hint'],q['kind'],q['level']
        if len(seen)==48:return

VERBS='play played playing football|read read reading books|eat ate eating lunch|write wrote writing letters|make made making kites|draw drew drawing pictures|take took taking photos|sing sang singing songs|see saw seeing birds|wash washed washing clothes|drink drank drinking milk|ride rode riding bikes'.split('|')
SCENES={
'xc-013':('鼓励一位遇到困难的同伴','演讲忘词|比赛落后|解题出错|第一次游泳|学骑车摔倒|拼错单词|画画不理想|不敢举手|练琴不顺利|朗读紧张|跳绳失败|排练跟不上','鼓励对方继续尝试','给出一条具体建议'),
'xc-014':('介绍你喜欢的作家','作家的一本书|作家笔下的角色|作品里的地点|作品里的动物|喜欢的开头|一个有趣的结尾|最难忘的情节|读过的一首诗|想问的问题|最喜爱的故事|想推荐的作品|从作品学到的道理','介绍一位作家','补充题中要求的内容'),
'xc-015':('围绕这个话题写一问一答','借书|喜欢冬天|早起|骑车上学|养花|学习英语|去博物馆|穿雨衣|节约用水|帮助同学|参加合唱队|喜欢数学','用 Why 询问原因','用 Because 回答'),
'xc-017':('针对这个情况提出健康建议','总是晚睡|不吃早餐|久坐不动|不爱喝水|看屏幕太久|很少运动|吃糖太多|不爱吃蔬菜|饭前忘记洗手|睡前忘记刷牙|坐姿不正确|周末不出门','提出一种好习惯','解释好处'),
'xc-018':('提出一个节水办法','刷牙|洗手|洗菜|浇花|洗车|打扫教室|洗衣服|洗澡|发现水管漏水|收集雨水|清洗餐具|清洗水果','写出具体做法','说明怎样节约水'),
'xc-019':('说明树木与这个场景的关系','炎热的操场|小鸟筑巢|春季植树|河边护土|果园丰收|城市空气|大风天气|公园散步|校园绿化|动物栖息|夏日树荫|山坡下雨','说出树木的一项作用','提出一项护树行动'),
'xc-036':('向同学礼貌地借物品','蓝色钢笔|英汉词典|剪刀|一张白纸|一支铅笔|一盒彩笔|一本笔记本|胶水|地图|一把雨伞|计算器|一本故事书','说清所借物品','礼貌请求并致谢'),
'xc-039':('写两句短文','昨天放学后|上个周日|上周的运动会|上周末的公园之行|昨天的午餐|上个儿童节|每天早上|平时的周末|每周五下午|每晚睡前|每天上学前|平常的课间','描述两项不同的活动','时态与给出的时间一致'),
'xe-01':('介绍季节里的活动','春天放风筝|夏天游泳|秋天摘苹果|冬天堆雪人|春天种树|夏天去海边|秋天远足|冬天滑冰|春天赏花|夏天吃西瓜|秋天观落叶|冬天看雪','说明季节和天气','写出相应活动'),
'xe-02':('介绍你喜欢的人','歌手|演员|作家|老师|球员|画家|科学家|同学|运动员|家人|钢琴家|舞蹈家','说明身份','给出喜欢的原因'),
'xe-03':('用过去时描述过去认识的人','幼儿园老师|小学同桌|旧邻居|以前的朋友|儿时的自己|小时候的妈妈|小时候的爸爸|童年玩伴|曾经的队长|从前的班长|年轻时的爷爷|年轻时的奶奶','介绍人物','用过去时描述特点'),
'xe-04':('回忆一次观察活动','参观农场|去海边|观察蚂蚁|参观科技馆|观察月亮|记录植物生长|观察小鸟|去动物园|参观果园|去植物园|观察彩虹|观察云朵','交代过去的活动','描述看见的现象'),
'xe-05':('用 be going to 写节日计划','春节|元宵节|儿童节|劳动节|国庆节|中秋节|端午节|教师节|新年|母亲节|父亲节|重阳节','写出节日活动','说明和谁一起'),
'xe-06':('回忆上个儿童节','表演节目|和朋友野餐|玩游戏|看电影|去公园|参观博物馆|收到礼物|唱歌|跳舞|踢足球|读故事|参加班会','用过去时描述活动','描述当时的感受'),
'xe-07':('用 can 描述感官体验','雨后的公园|清晨的校园|安静的夜晚|海边|森林里|夏日池塘|下雪的街道|风中的树叶|春天的花园|秋天的田野|动物园|山间小溪','写出能看到的景象','写出能听到的声音'),
'xe-08':('用 will 写中学计划','读书|学数学|认识朋友|早起|参加社团|锻炼身体|提高英语|学乐器|参加比赛|帮助同学|记录日记|管理时间','写出目标','说明具体做法'),
'xe-09':('向外国同学介绍中国','春节|长城|熊猫|北京|许昌|河南|中秋节|中国茶|饺子|汉字|黄河|中国剪纸','介绍主题的一项特点','说明推荐或喜爱的原因'),
'xe-10':('写一条毕业留言','同桌|班主任|英语老师|数学老师|好友|班长|图书管理员|音乐老师|体育老师|美术老师|球队队友|学习伙伴','向对方表示感谢','表达祝愿')}

def english(k):
    if k in SCENES:
        topic,contexts,a,b=SCENES[k]
        for c in contexts.split('|'):
            yield f'情境为“{c}”。请用英语{topic}。{a}，{b}。',f'核对要点：{a}，{b}。','先确定对象和时间，再组织完整的表达。','manual',2,[a,b,'句意连贯，语法和拼写正确']
        return
    for i,v in enumerate(VERBS):
        verb,past,ing,obj=v.split(' ',3)
        who=['Amy','We','The boys','Ben','They','I'][i%6]
        be='am' if who=='I' else 'is' if who in ('Amy','Ben') else 'are'
        place=['in the garden','at the cinema','in the kitchen','at school','in the classroom','at home',
               'in the library','at the zoo','in the park','at the station','in the shop','on the farm'][i]
        if k in ('xc-011','xc-048'):
            tense=k=='xc-011'
            ans=('were' if be=='are' else 'was') if tense else be
            text=f"{who} ___ {place} "+('yesterday.' if tense else 'now.')+' 填 be 动词。'
        elif k in ('xc-012','xc-016','xc-034','xc-032','xc-033','xc-049'):
            if k=='xc-033':text,ans=f'Look! {who} ___ ({verb}) {obj}. 填完整的现在进行时。',be+' '+ing
            elif k=='xc-049':text,ans=f'We often ___ ({verb}) {obj}. 填动词原形。',verb
            elif k=='xc-032':text,ans=f'Mia ___ ({verb}) {obj} every week.',verb+('es' if verb=='wash' else 's')
            elif k=='xc-016':text,ans=f'Last year our team leader ___ ({verb}) {obj} with us.',past
            elif k=='xc-012':text,ans=f'{who} ___ ({verb}) {obj} yesterday.',past
            else:text,ans=f'{who} ___ ({verb}) {obj} last Sunday.',past
        elif k=='xc-030':
            noun,ans='leaf leaves|bus buses|baby babies|city cities|tooth teeth|foot feet|sheep sheep|man men|woman women|potato potatoes|watch watches|class classes'.split('|')[i].split()
            text=f'写出 {noun} 的常用复数形式。'
        elif k=='xc-031':
            pron,ans='I mine|you yours|he his|she hers|we ours|they theirs|I my|you your|he his|she her|we our|they their'.split('|')[i].split()
            text=f'This is ___ ({pron}) notebook.' if i>=6 else f'That notebook is ___ ({pron}).'
        elif k=='xc-035':
            t,ans='noon at|night at|Monday on|Saturday on|six at|May in|winter in|August in|midnight at|Tuesday on|2024 in|spring in'.split('|')[i].split()
            text=f'We met ___ {t}. 填时间介词。'
        elif k=='xc-037':
            text,ans=f'Amy has {i+3} pencils. She gives Ben {i+1} and buys {i+4} more. How many pencils does she have now? 只填数字。',str(i+6)
        elif k=='xc-038':
            t,ans='We see pandas and lions. zoo|We borrow books and read quietly. library|I order dinner and pay the waiter. restaurant|I buy stamps and mail a letter. post office|The nurse takes my temperature. hospital|We watch a film on a big screen. cinema|I see planes taking off. airport|We build sandcastles by the sea. beach|The teacher writes on the board. classroom|I cook soup here. kitchen|We see old paintings and ancient tools. museum|We feed cows and collect eggs. farm'.split('|')[i].split('. ')
            other=['bank','beach','airport','farm','zoo','kitchen','classroom','library','station','garden','restaurant','cinema'][i]
            opts=[ans,other] if i%2 else [other,ans]
            text=f'{t}. Where are we most likely? 选填 {opts[0]} 或 {opts[1]}。'
        elif k=='xc-047':
            t,ans='my father He|my aunt She|my parents They|my sister and I We|a book It|my brothers They|my mother She|my grandfather He|a bag It|Tom and I We|two pens They|my uncle He'.split('|')[i].rsplit(' ',1)
            text=f'用一个英语主格人称代词替换 {t}。'
        elif k=='xc-050':
            t,ans='___ do you live? In Xuchang. Where|___ is that girl? My sister. Who|___ are you late? Because I missed the bus. Why|___ is your birthday? In June. When|___ do you get to school? By bus. How|___ is your name? Lily. What|___ old are you? Eleven. How|___ colour is it? Blue. What|___ bag is this? Jack’s. Whose|___ many books are there? Five. How|___ is the cat? Under the chair. Where|___ time is it? Nine. What'.split('|')[i].rsplit(' ',1)
            text=t+' 填一个疑问词。'
        elif k=='xc-051':
            t,ans='上周 last week|明年 next year|今天 today|今晚 tonight|去年 last year|昨天早上 yesterday morning|下个月 next month|上个月 last month|明天早上 tomorrow morning|前天 the day before yesterday|后天 the day after tomorrow|下周一 next Monday'.split('|')[i].split(' ',1)
            text=f'把“{t}”译成英语。'
        else:raise ValueError(k)
        yield text,ans,'根据题中线索判断词义、时间和主语，检查答案。','word',1 if i%2==0 else 2

def expand(pack):
    seen={q['text'] for n in pack['nodes'] for q in n['questions']}
    for node in pack['nodes']:
        k=node['id']
        for text,answer,hint,kind,level,*rubric in (maths if node['subject']=='数学' else english)(k):
            if text in seen:continue
            seen.add(text)
            q=dict(id='rot-'+digest(k+text+answer)[:24],text=text,answer=answer,kind=kind,
                   level=level,hint=hint,practice=True)
            if rubric:q['criteria']=rubric[0]
            node['questions'].append(q)

def history(papers):
    used=Counter()
    last={}
    for p in papers:
        for item in p['items']:
            key=item['qid']
            used[key]+=1
            last[key]=max(last.get(key,0),p['start'])
    return used,last

def pick(pool,used,last,now,seed,previous):
    # Random order within a priority group. The same reviewed plan survives reloads.
    def rank(q):
        key=q['id']
        return (key==previous,last.get(key,0)>now-7*DAY,used.get(key,0),last.get(key,0)//DAY)
    best=min(map(rank,pool))
    available=[q for q in pool if rank(q)==best]
    return available[int(digest(seed),16)%len(available)]
