"""Reviewed, deterministic exercises produced from a source event and its rule."""
from fractions import Fraction
from hashlib import sha256
from rules import check

def proposal(e,turn,focus):
    k=e['node']
    ident=sha256(f"v1/{e['id']}/{turn}/{focus}".encode()).hexdigest()
    n=(int(ident[:8],16)+turn)%13+3
    m=int(ident[8:12],16)%6+2
    level=1 if focus=='基础' else 2
    kind='number'
    if k in ('xc-001','xc-042'):
        if level==1:t,a,h=f'{4*n} 张卡片的 3/4 是多少张？',3*n,'全部数量乘对应分数。'
        else:t,a,h=f'{4*n} 本书借出 1/4，又借出余下的 1/3，还剩几本？',2*n,'两次借出的单位量不同。先算第一次剩余的 3/4。'
        if k=='xc-042':
            t,a,h=f'把纸带平均分成 {n+m} 段，取走 {m} 段。'+('取走' if level==1 else '剩下')+'的占原纸带的几分之几？',Fraction(m if level==1 else n,n+m),'分母是总份数，分子是所求份数。'
    elif k=='xc-002':
        t,a,h=(f'计算 {n} ÷ 1/{m}。' if level==1 else f'全程的 1/{m} 是 {n} 千米，全程几千米？'),n*m,'除以分数等于乘它的倒数。'
    elif k in ('xc-003','xm-01','xm-02'):
        t,a,h=(f'气温从 −{m}℃ 上升到 {n}℃，升高了几摄氏度？' if level==1 else f'潜水员在海面以下 {n} 米，浮标在海面以上 {m} 米，垂直距离几米？'),n+m,'跨过零点，两段距离相加。'
    elif k in ('xc-004','xc-005'):
        t=f'圆形场地的'+(f'半径为 {n}' if level==1 else f'直径为 {2*n}')+' 米，π 取 3.14。'
        if k=='xc-004':t+='绕场地一圈走几米？';a=Fraction(314*2*n,100);h='圆周长等于直径乘 π。'
        else:t+='面积为多少平方米？';a=Fraction(314*n*n,100);h='半径平方后乘 π。'
    elif k in ('xc-006','xc-028','xc-041'):
        t,a,h=(f'三次成绩分别为 {n}、{n+m}、{n+2*m} 分，平均几分？' if level==1 else f'三次平均 {n+m} 分，前两次得 {n} 和 {n+2*m} 分，最后一次几分？'),n+m,'总和等于平均数乘次数。'
    elif k in ('xc-007','xc-008','xc-025','xm-03','xm-04','xm-05'):
        t,a,h=(f'{n*20} 元的 15% 是几元？' if level==1 else f'一种商品原价 {20*n} 元，下调 15% 后售价几元？'),(3*n if level==1 else 17*n),'先区分变化量和变化后的总量。'
        if k=='xm-03':t,a,h=(f'原价 {10*n} 元，打八折后几元？' if level==1 else f'八折后 {8*n} 元，原价几元？'),(8*n if level==1 else 10*n),'现价是原价的 80%。'
        if k=='xm-04':t,a,h=f'去年产量 {10*n} 千克，今年'+('增加' if level==1 else '减少')+'二成。今年几千克？',(12*n if level==1 else 8*n),'二成表示 20%。'
        if k=='xc-008':t,a,h=f'每天用水 {20*n} 升，节水 15%，'+('节约' if level==1 else '现在使用')+'几升？',(3*n if level==1 else 17*n),'分清节约量和剩余量。'
        if k=='xm-05':t,a,h=(f'订单额 {20*n} 元，服务费 5%，服务费几元？' if level==1 else f'服务费按订单额的 5% 收取，已知服务费 {n} 元，订单额几元？'),(n if level==1 else 20*n),'先确定服务费的计算基数。'
    elif k in ('xc-010','xm-19'):
        t,a,h=f'有 {m} 种颜色的球，每种足够多。至少取几球一定有 {n} 个同色？',m*(n-1)+1,'先考虑每种颜色都只差一个球的情况。'
        if level==1:t,a=f'{m*n+1} 本书放入 {m} 个抽屉，一定有一个抽屉至少有几本书？',n+1;h='尽量均分，仍有余数时商加 1。'
    elif k=='xc-024':
        den=m*n
        t,a,h=f'计算 1/{m} '+('+' if level==1 else '−')+f' 1/{den}。',Fraction(n+(1 if level==1 else -1),den),'先通分，再加减分子。'
    elif k=='xc-040':
        t,a,h=(f'{n} × {m} 等于多少？' if level==1 else f'{n*m} 张卡片平均分给 {m} 人，每人几张？'),(n*m if level==1 else n),'用乘除互逆复查。'
    elif k in ('xc-011','xc-048','xc-032','xc-034','xc-012','xc-016'):
        kind='word'
        who=['Ben','They','Lucy','We'][n%4];many=who in ('They','We')
        if k in ('xc-011','xc-048'):
            past=k=='xc-011'
            t=f"{who} ___ at school "+('yesterday' if past else 'now')+'。填 be 动词。'
            a=('were' if many else 'was') if past else ('are' if many else 'is')
            h='先看时间，再根据主语选 be 动词。'
            if level==2:t='___ '+who+' at school '+('yesterday' if past else 'now')+'? 填 be 动词。'
        else:
            present=k=='xc-032'
            v,past=[('help','helped'),('visit','visited'),('meet','met'),('call','called')][m%4]
            if level==1:
                t=f"{who} ___ ({v}) a friend "+('every week.' if present else 'last week.')
                a=(v if many else v+'s') if present else past
            else:
                t='___ '+who+' '+v+' a friend '+('every week?' if present else 'last week?')+' 填助动词。'
                a=('Do' if many else 'Does') if present else 'Did'
            h='一般疑问句由助动词表示时态，实义动词用原形。'
    else:
        spec=more(k,n,m,level)
        if not spec:return None
        t,a,h,kind=spec
    q=dict(id='var-'+ident,node=k,kind=kind,level=level,text=t,answer=str(a),hint=h,source=e['id'],focus=focus)
    if check(q,str(a)) is False:raise ValueError('变式答案校验异常')
    return q

def candidates(events,stored,questions):
    """Only one active suggestion for the last error per skill."""
    latest={}
    seen={questions[e['qid']]['text'] for e in events if e['qid'] in questions}
    seen.update(x['text'] for x in stored)
    for e in events:
        if (not e['ok'] or e['hint']) and e.get('reason'):latest[e['node']]=e
    used={v['source'] for v in stored}
    out=[]
    for e in reversed(latest.values()):
        if e['id'] in used:continue
        focus='基础' if any(x in e['reason'] for x in ('口诀','计算','分母','单复数','时态','公式','定义')) else '迁移'
        for f in [focus,'迁移' if focus=='基础' else '基础']:
            for turn in range(20):
                q=proposal(e,turn,f)
                if not q:break
                if q['text'] not in seen:
                    out.append({**q,'reason':e['reason']})
                    break
    return out

def pending_variants(events,stored):
    """Original must first have been independently corrected after its source event."""
    seq={e['id']:i for i,e in enumerate(events)}
    done={e['qid']:i for i,e in enumerate(events) if e['ok'] and not e['hint']}
    started={e['qid'] for e in events}
    selected={}
    for q in stored:
        i=seq.get(q['source'])
        if i is None or q['id'] in started:continue
        if done.get(events[i]['qid'],-1)>i:selected.setdefault(q['node'],q['id'])
    return selected

def more(k,n,m,level):
    skill=level==1
    area=n*m
    pi=Fraction(314,100)
    a1={
        'xc-000':(f'位置（列，行）为（{n}，{m}），列号增加 {m}，行号不变。求新列号。',n+m,'列号写在第一位。'),
        'xc-009':(f'把 {n}/20 化成小数。',Fraction(n,20),'用分子除以分母。'),
        'xc-020':(f'将 {100*n+10*m+3} 四舍五入到百位。',100*(n+int(m>=5)),'看十位是否达到 5。'),
        'xc-021':(f'简算 25 × {n} × 4。',100*n,'先把 25 与 4 相乘。'),
        'xc-022':(f'{n}.{m} 千克合多少克？',1000*n+100*m,'1 千克等于 1000 克。'),
        'xc-023':(f'{3*n} 和 {4*n} 的最大公因数是多少？',n,'找两个数都能整除的最大正整数。'),
        'xc-026':(f'三角形底 {2*n} 米，高 {m} 米，求面积，单位平方米。',area,'底乘高再除以 2。'),
        'xc-027':(f'长方体长 {n}、宽 {m}、高 4 分米，体积是多少立方分米？',area*4,'长乘宽乘高。'),
        'xc-029':(f'骑行速度为每小时 {2*n} 千米，半小时行多少千米？',n,'先把半小时写为 0.5 小时。'),
        'xc-043':(f'计算 {n/10:.1f} × {m}。',Fraction(area,10),'积的小数位数由两个因数决定。'),
        'xc-044':(f'{n} 米 {m} 厘米等于几厘米？',100*n+m,'先把米换成厘米再相加。'),
        'xc-045':(f'长方形长 {n+m} 米，宽 {m} 米，面积几平方米？',(n+m)*m,'长乘宽。'),
        'xm-06':(f'题设本金 {100*n} 元，年利率 {m}%，按单利算一年利息多少元？',area,'本金乘年利率。'),
        'xm-07':(f'圆柱底面周长 {n} 分米，高 {m} 分米，侧面积几平方分米？',area,'侧面积等于底面周长乘高。'),
        'xm-08':(f'圆柱一个底面面积 {n}，侧面积 {10*m}，封闭表面积是多少？单位均为平方厘米。',2*n+10*m,'封闭圆柱有两个底面。'),
        'xm-09':(f'圆柱底面积 {2*n} 平方厘米，高 {m} 厘米，体积几立方厘米？',area*2,'用底面积乘高。'),
        'xm-10':(f'圆锥底面积 {3*n} 平方厘米，高 {m} 厘米，体积几立方厘米？',area,'底面积乘高再除以 3。'),
        'xm-11':(f'求 {n} 比 {n+m} 的比值。',Fraction(n,n+m),'前项除以后项。'),
        'xm-12':(f'{area+n} 本书按 1 比 {m} 分，较少的一份有几本？',n,'总量除以总份数。'),
        'xm-13':(f'若 1 比 {m} 等于 {n} 比 x，求 x。',area,'外项积等于内项积。'),
        'xm-14':(f'每本 {m} 元，购买 {n} 本需要几元？',area,'单价一定，总价和数量成正比例。'),
        'xm-15':(f'{area} 个球平均装进 {m} 箱，每箱几球？',n,'总数不变，两量的乘积不变。'),
        'xm-16':(f'图上 1 厘米代表 {n} 千米，图上 {m} 厘米代表几千米？',area,'实际距离与图上长度成正比例。'),
        'xm-17':(f'将边长 {n} 厘米的正方形边长扩大到原来的 {m} 倍，新边长几厘米？',area,'边长按倍数变化。'),
        'xm-18':(f'扇形图中 25% 代表 {n} 人，总数是多少人？',4*n,'部分除以部分所占百分比。'),
        'xm-20':(f'{m} 小时共行驶 {area*5} 千米，平均每小时几千米？',n*5,'总路程除以总时间。')
    }
    a2={
        'xc-000':(f'某点移动后在（{n+m}，{m}），此前列号增加了 {n}。原列号是多少？',m,'逆向还原列号。'),
        'xc-009':(f'把 {n}/20 写成百分数，带 %。',str(5*n)+'%','先通分为百分之几。'),
        'xc-020':(f'整数四舍五入到百位得到 {100*n}，该整数最小是多少？',100*n-50,'从进位的临界值思考。'),
        'xc-021':(f'简算 99 × {n+m}。',99*(n+m),'把 99 写成 100 减 1。'),
        'xc-022':(f'{100*n+m} 平方分米是多少平方米？',Fraction(100*n+m,100),'面积单位每相邻一级进率为 100。'),
        'xc-023':(f'两盏灯分别每 {2*n}、{3*n} 秒闪一次，同时闪后再过几秒首次同时闪？',6*n,'寻找最小公倍数。'),
        'xc-026':(f'长方形周长 {2*(n+2*m)} 米，宽 {m} 米，求面积，单位平方米。',(n+m)*m,'用半周长减宽求长。'),
        'xc-027':(f'长方体水槽内底面长 {n} 分米、宽 {m} 分米，水深 2 分米，水有几升？',area*2,'按水深计算，1 立方分米等于 1 升。'),
        'xc-029':(f'甲乙相距 {(n+m)*3} 千米，时速分别为 {n}、{m} 千米，同时相向而行几小时相遇？',3,'总距离除以速度和。'),
        'xc-043':(f'每米 {n/10:.1f} 元，买 {m/10:.1f} 米需多少元？',Fraction(area,100),'小数乘法注意两项的小数位数。'),
        'xc-044':(f'{n} 千米减去 {m*10} 米，还剩多少米？',1000*n-10*m,'先统一为米。'),
        'xc-045':(f'边长 {n+m} 厘米的正方形剪去边长 {m} 厘米的正方形，剩几平方厘米？',(n+m)**2-m*m,'分别求面积再相减。'),
        'xm-06':(f'题设本金 {100*n} 元，年利率 {m}%，按单利算两年本息共多少元？',n*100+area*2,'本息包含本金。'),
        'xm-07':(f'圆柱底面直径 {n} 厘米，高 {m} 厘米，侧面积几平方厘米？π 取 3.14。',pi*area,'先算周长，再乘高。'),
        'xm-08':(f'圆柱形无盖桶半径 {m} 分米，高 {n} 分米，表面积几平方分米？π 取 3.14。',pi*(m*m+2*area),'侧面积加一个底面积。'),
        'xm-09':(f'圆柱体积 {area*3} 立方厘米，底面积 {m} 平方厘米，求高，单位厘米。',3*n,'体积除以底面积。'),
        'xm-10':(f'圆锥体积 {area} 立方厘米，底面积 {3*m} 平方厘米，求高，单位厘米。',n,'体积先乘 3 再除以底面积。'),
        'xm-11':(f'{10*n} 厘米与 {m} 米的比值是多少？',Fraction(n,10*m),'先换算为同一单位。'),
        'xm-12':(f'两组人数比为 {m+1} 比 {m}，相差 {n} 人，共有几人？',(2*m+1)*n,'人数差对应一份。'),
        'xm-13':(f'x 比 {n*m} 等于 1 比 {m}，求 x。',n,'两边比值相等。'),
        'xm-14':(f'{m} 件商品 {area} 元，同价买 {m+2} 件花几元？',n*(m+2),'先求一件的价格。'),
        'xm-15':(f'{2*m} 名同效率工人做 {n} 天完成一项工作，改由 {m} 人做需几天？',2*n,'总工作量不变。'),
        'xm-16':(f'地图比例尺为 1 比 {m*100000}，图上 {n} 厘米表示实际几千米？',area,'1 千米是 100000 厘米。'),
        'xm-17':(f'一个长方形面积 {n}，各边都扩大到原来的 {m} 倍，新面积是多少？',n*m*m,'面积倍率是边长倍率的平方。'),
        'xm-18':(f'扇形图中 72 度的部分代表 {n} 本书，一共有多少本？',5*n,'先求圆心角占整圆的比例。'),
        'xm-20':(f'先以每小时 {n} 千米走一小时，再以每小时 {n+2*m} 千米走一小时，平均时速几千米？',n+m,'总路程除以总时间。')
    }
    if k in a1:return (*(a1 if skill else a2)[k],'number')
    if k=='xc-046':
        d='东南西北';j=n%4
        return (f'面朝{d[j]}，转向'+('右' if skill else '左')+'手方向，现在面朝哪里？只写一个汉字。',d[(j+(1 if skill else -1))%4],'先在纸上标出四个方向。','word')
    words={
     'xc-030':('Three ___ (box) are here.','boxes','Two ___ (mouse) are here.','mice'),
     'xc-031':('Mia has a pen. It is ___ (she).','hers','This is my book. That one is ___ (you).','yours'),
     'xc-033':('Look! He ___ (jump).','is jumping','They ___ (dance) now.','are dancing'),
     'xc-035':('I study ___ the morning. 填时间介词。','in','We leave ___ Sunday morning. 填时间介词。','on'),
     'xc-037':(f'Mia has {n} red pens and {m} blue pens. How many red pens? 只填数字。',str(n),f'Mia has {n} red pens and {m} blue pens. How many pens in all? 只填数字。',str(n+m)),
     'xc-038':('A boy yawns before bed. Is he tired or hungry? 只填一词。','tired','Amy puts a candle on a cake and makes a wish. Is it likely a birthday or a picnic? 只填一词。','birthday'),
     'xc-047':('Ben is a boy. ___ is ten. 用人称代词。','He','Amy and I are friends. ___ go to school together. 用人称代词。','We'),
     'xc-049':('We ___ (have) lunch every day.','have','Does Amy ___ (wash) her hands?','wash'),
     'xc-050':('___ is the bag? In the car. 询问地点。','Where','___ does she like it? Because it is fun.','Why'),
     'xc-051':('用一个英文单词写出“明天”。','tomorrow','用英文写出“下周”。','next week')}
    if k in words:
        j=0 if skill else 2
        return (*words[k][j:j+2],'先看语境、主语和时间，再检查拼写。','word')
    tasks={
     'xc-013':('鼓励一位想放弃的同学','鼓励','建议一个具体行动'),
     'xc-014':('介绍喜欢的作家','作家名字','一本作品或喜欢的原因'),
     'xc-015':('向同学询问喜欢一项运动的原因','why 问句','用 because 回答'),
     'xc-017':('提出健康生活建议','健康习惯','说明好处'),
     'xc-018':('提出一个节水办法','具体的动作','解释原因'),
     'xc-019':('说说树木的作用','一种作用','再提出一个护树办法'),
     'xc-036':('向同学礼貌地借一本词典','物品和请求','再表示感谢'),
     'xc-039':('记录昨天放学后的活动','过去式动作','说明活动地点'),
     'xe-01':('谈谈一个喜欢的季节','季节名称','说明天气特点'),
     'xe-02':('介绍一位喜欢的歌手','歌手名字','说明喜欢的原因'),
     'xe-03':('介绍小时候认识的人','过去的身份','补充一项特点'),
     'xe-04':('描述上次郊游','过去的活动','说明看见了什么'),
     'xe-05':('用 going to 表达过节安排','一项计划','说明同行人'),
     'xe-06':('描述上次儿童节','过去式活动','说说当时的感受'),
     'xe-07':('用 can 描述窗外的天气','看到的景象','听到的声音'),
     'xe-08':('用 will 说说升入中学后的计划','学习计划','描述如何落实'),
     'xe-09':('介绍家乡','家乡的位置','介绍一处景点'),
     'xe-10':('向即将毕业的同桌告别','表达感谢','表达祝愿')}
    if k in tasks:
        topic,a,b=tasks[k]
        rubric=a if skill else a+'，'+b
        return ('请用英文'+topic+'。要求写出'+rubric+'。','核对要点：'+rubric+'。意思完整，目标表达与时态正确。','先确定对象与时态，再检查句子是否完整。','manual')
