from evaluator import Evaluator
rv = Evaluator('config/rubric.json')
text = "Well, this number has tried to reach you a few times nonstop today to be fair. It might be someone who really needs to get through. But also just some persistent spam caller. Would you like me to note it down and remind you to check back when you're Free?"
features = {'speed': 120.0, 'clarity': 0.05, 'volume': 0.02}
score, _, answers = rv.evaluate(text, features)
print(score)
print('appropriateness:', answers['appropriateness']['label'])
print('connection:', answers['connection']['label'])
print('delivery:', answers['delivery']['label'])
print('overall:', answers['overall']['label'])
print('comment:', rv.build_comment(answers))
