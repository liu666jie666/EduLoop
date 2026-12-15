"""Frozen criteria and bounded, exact arithmetic checks. No code evaluation."""
from fractions import Fraction
import re, unicodedata

EN={
'b14-1':'表达最喜爱的作家|人名与题意一致|句子完整，所属关系正确',
'b15-1':'保留两句原意|用 because 连接正确的原因|主语与动词搭配正确',
'b17-1':'谈到运动|说明对健康有益|写出完整正确的一句',
'b18-1':'建议涉及节水|给出可操作的动作|建议或祈使表达正确',
'b19-1':'回答树的作用|写出一项合理益处|用完整句作答',
'b36-0':'明确借尺子|使用礼貌请求|人称与动词搭配正确',
'b36-1':'地点为图书馆|明确询问路线|问句语序正确',
'b36-2':'明确借橡皮|使用礼貌请求|人称与动词搭配正确',
'b36-3':'地点为动物园|明确询问路线|问句语序正确',
'b39-0':'描述周末习惯|写出两项不同活动|两句完整，一般现在时正确',
'b39-1':'符合昨天的情境|写出两个不同动作|两句完整，过去时正确',
'b39-2':'符合每天早晨的情境|写出两项活动|两句完整，一般现在时正确',
'b39-3':'符合上周六的情境|写出两项活动|两句完整，过去时正确',
'xe-01-2':'说明喜欢的季节|活动与季节相符|两句完整，表达正确',
'xe-02-2':'问对方最喜欢的歌手|回答自己最喜欢的歌手|问答句型正确',
'xe-03-2':'说明人物身份|描述人物特点|两句完整，过去时正确',
'xe-05-2':'说明节日|说明计划的活动|be going to 结构正确',
'xe-06-2':'符合去年儿童节的情境|包含两个动作|两个动作都用正确的过去时',
'xe-08-2':'符合中学学习情境|给出两项具体计划|两句均正确使用 will 和动词原形',
'xe-09-2':'许昌位置正确|特色合理|两句话表达完整',
'xe-10-2':'向同学道谢|表达祝愿|两句话完整得体'}
MATH='''按先后顺序表示变化|正确处理基准与方向
正确表示两点的位置|说明所得位置为何居中
区分相同原价下的两次售价|正确使用价格差
区分两次变化的基准量|正确处理增减成数
区分成交价和总付款|费用计算基准正确
区分本金与本息|符合两年单利条件
正确识别标签对应的面|长度与面积单位一致
正确识别封闭圆柱的各个面|使用题定圆周率
正确处理水量单位|说明水量与高度的关系
符合等底等高条件|正确使用体积差
两段路程单位一致|比的顺序正确
对应人数差和份数差|说明怎样求总人数
比例各项对应正确|等式变形合理
符合匀速印刷条件|正确对应页数与时间
区分增员前后的工作量|只计算剩余时间
统一图上和实际距离单位|比例尺形式正确
区分面积比与边长比|缩小方向正确
正确解释扇形所占比例|明确部分与总体关系
考虑最不利的抽取次序|说明为什么次数足够且最少
符合往返路程相同的条件|按全程解释平均速度'''.splitlines()

def prepare(q,subject):
    code=q['id']
    math=subject=='数学'
    criteria=[]
    if q['kind']=='manual':
        criteria=(EN.get(code,'完成题目要求的各项任务|内容切题且意思完整|目标句型、时态和语法正确') if not math else '数量关系符合题意|运算或推理成立|结果和单位符合要求').split('|')
    elif math and re.fullmatch(r'xm-(0[1-9]|1[0-9]|20)-2',code):
        criteria=MATH[int(code[3:5])-1].split('|')
    return dict(rubric=q.get('criteria',criteria),math=math,working='',scoreVersion='points-1')

def value(expr):
    # Small grammar for signed decimals, fractions, parentheses and postfix percent.
    tokens=re.findall(r'[0-9]+(?:\.[0-9]+)?|\.[0-9]+|\S',expr)
    if len(tokens)>80 or any(len(t)>24 for t in tokens):raise ValueError()
    tokens.reverse()
    def parse(priority=0):
        t=tokens.pop()
        if t=='(':
            n=parse()
            if tokens.pop()!=')':raise ValueError()
        elif t in ('+','-'):n=parse(3)*(-1 if t=='-' else 1)
        elif re.fullmatch(r'[0-9]+(?:\.[0-9]+)?|\.[0-9]+',t):n=Fraction(t)
        else:raise ValueError()
        if tokens and tokens[-1]=='%':
            tokens.pop();n/=100
        while tokens and {'+':1,'-':1,'*':2,'/':2}.get(tokens[-1],0)>priority:
            op=tokens.pop()
            y=parse(1 if op in '+-' else 2)
            if op=='+':n+=y
            elif op=='-':n-=y
            elif op=='*':n*=y
            else:n/=y
        return n
    result=parse()
    if tokens:raise ValueError()
    return result

def inspect(line):
    if re.search(r'[^0-9０-９.．＋+－−*/÷×＝=（）()％%＊／\s-]',line):return None
    s=unicodedata.normalize('NFKC',line).translate(str.maketrans('×÷−','*/-'))
    if '=' not in s or len(s)>200:return None
    if any(re.search(r'/\s*[0-9.]+\s*/',side) for side in s.split('=')):return None
    try:return len({value(part) for part in s.split('=')})==1
    except (ValueError,IndexError,ZeroDivisionError):return None

def evaluate(item,q,objective):
    rows=[line.strip() for line in item['working'].splitlines() if line.strip()]
    item['lines']=[dict(text=t,equal=inspect(t)) for t in rows]
    item['objective']=objective
    if rows and not item['rubric']:item['rubric']=['列式或推理符合题意']
    if objective is False and q['kind']=='manual':return False
    if item['rubric'] or rows:return None
    return objective

def grade(item,mark):
    labels=item['rubric']
    points=mark.get('points')
    steps=mark.get('steps')
    for data,n in [(points,len(labels)),(steps,len(item['lines']))]:
        if not isinstance(data,list) or len(data)!=n or any(type(v)!=bool for v in data):
            raise ValueError('请逐一确认评分点和每一步')
    if mark.get('confirmed') is not True:raise ValueError('请家长确认分项核分结果')
    if any(v and row['equal'] is False for v,row in zip(steps,item['lines'])):
        raise ValueError('数值不等的算式不能标为正确，请核对首错步骤')
    if item['math'] and not steps and not all(v is False for v in points):
        raise ValueError('原答缺少过程，请将过程项标为未通过。补讲仅用于诊断')
    item['marks']=dict(points=points,steps=steps,confirmed=True)
    return item['objective'] is not False and all(points) and all(steps) and (not item['math'] or bool(steps))
