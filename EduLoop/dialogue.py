"""Prompt pairs and local checks. Never a mastery judgement."""
import re
SCENES={
 'yesterday':('昨日活动','What did you do yesterday?','Who was with you, and how did you feel?',r'\b(\w+ed|was|were|went|did|saw|met|read|ate|had)\b','过去式'),
 'season':('季节与活动','Which season do you like best?','What do you usually do in that season?',r'\b(spring|summer|autumn|fall|winter)\b','季节名称'),
 'singer':('喜爱的人物','Who is your favourite singer or writer?','Why do you like this person?',r'\b(because|so|for)\b','原因表达'),
 'person':('过去认识的人','Who was your first English teacher? Use a nickname.','What was this teacher like?',r'\b(was|were)\b','过去的状态'),
 'trip':('科学观察','What did you see on your last school trip?','What did you learn from it?',r'\b(saw|found|learnt|learned|noticed|observed)\b','观察或学习的过去式'),
 'festival':('节日计划','What are you going to do at the Spring Festival?','Who is going to join you?',r'\bgoing to\b','be going to 计划句型'),
 'children':('儿童节回忆',"What did you do on Children's Day last year?",'What was your favourite part?',r'\b(was|were|sang|danced|played|went|had)\b','过去活动'),
 'weather':('天气与感官','What can you see outside today?','What sounds can you hear?',r'\b(see|hear)\b','感官动词'),
 'school':('中学生活','What will you study in middle school?','How will you practise English?',r"\bwill\b|['’]ll\b",'will 表示计划'),
 'xuchang':('介绍家乡','Where is Xuchang?','What would you show a friend there?',r'\b(Henan|China)\b','地点'),
 'goodbye':('毕业告别','What would you like to say to your classmates?','What do you wish for them?',r'\b(thank|thanks|wish|hope|best)\b','感谢或祝愿'),
 'trees':('保护环境','What do trees do for us?','How can we protect them?',r'\b(give|help|provide|can|should)\b','作用或建议')
}
def prompts():
    return {k:list(v[:3]) for k,v in SCENES.items()}
def feedback(scene,turns):
    target=SCENES[scene]
    found=re.search(target[3],' '.join(turns),re.I)
    return ('你用到了 “'+found.group(0)+'”。请检查它在句中的用法。' if found else '对照原稿检查是否写清了'+target[4]+'。')+' 任选一句，补充一个具体细节后改写。'

def followup(scene,answer):
    """Use a bounded follow-up, never send the learner answer to a model pre-summary."""
    branches={
      'season':[(r'\bwinter\b','What do you like to do on cold winter days?'),(r'\bsummer\b','Where do you go on hot summer days?')],
      'yesterday':[(r'\b(read|book|library)\b','What was the story about?'),(r'\b(football|soccer|basketball)\b','Who played with you, and how did the game go?')],
      'trip':[(r'\b(birds?|animals?|zoo)\b','What did one of the animals do?')],
      'school':[(r'\bmath(s)?\b','How will you practise maths after class?')],
      'trees':[(r'\bshade\b','Where could we plant trees to give people shade?')],
      'festival':[(r'\b(dumplings?|cook)\b','Who is going to help you in the kitchen?')],
      'weather':[(r'\b(rain|raining|rainy)\b','What does the rain sound like?')],
      'xuchang':[(r'\bhenan\b','Which place in Xuchang would you visit with a friend?')],
    }
    for pattern,q in branches.get(scene,[]):
        if re.search(pattern,answer,re.I):return q
    return SCENES[scene][2]
