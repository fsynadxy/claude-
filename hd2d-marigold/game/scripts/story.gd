class_name Story
## All the game's text in one place.
## A line is {speaker, portrait, text}; the heroine speaks with her portrait.

const HERO := "小橘"


static func me(text: String) -> Dictionary:
	return {speaker = HERO, portrait = true, text = text}


static func info(text: String, speaker := "") -> Dictionary:
	return {speaker = speaker, portrait = false, text = text}


static func intro() -> Array:
	return [
		me("……终于到了，橘花小镇。风里有烤南瓜和落叶的味道。"),
		me("今晚就是[color=#ffb070]秋灯祭[/color]了。可是听说昨夜一阵大风，把古树上的「橘灯花」全吹散了……"),
		me("没有橘灯花，古树就点不亮。一共八朵——我来把它们找回来吧！"),
		info("收集散落在小镇各处的 [color=#ffb070]8 朵橘灯花[/color]，带到北边山丘上的古树前。", "提示"),
	]


static func first_flower() -> Array:
	return [me("找到了！花瓣还暖暖的，像一小团夕阳。")]


static func all_flowers() -> Array:
	return [me("八朵全部找齐了！快去北边山丘上的古树那里吧。")]


static func for_id(id: String, flowers: int, total: int) -> Array:
	match id:
		"sign_welcome":
			return [info("「欢迎来到橘花小镇」\n↑ 中央广场 · 古树之丘", "路牌")]
		"sign_crossroads":
			return [info("← 磨坊小屋　　旅店「暖炉亭」 →\n↓ 南瓜田 · 小桥", "路牌")]
		"sign_hill":
			return [info("「古树之丘」\n传说秋灯祭的夜晚，古树会为找回花朵的人点亮千盏灯。", "路牌")]
		"door_HouseW1":
			return [me("门上挂着干花环。屋里传来烤南瓜派的香味……好饿。")]
		"door_HouseW2":
			return [me("门缝里传出织布机咔嗒咔嗒的声音。大家都在准备祭典的衣裳吧。")]
		"door_Inn":
			return [info("「暖炉亭」今晚客满，敬请谅解。", "告示"), me("看来很多人都是来看秋灯祭的呢。")]
		"door_HouseE2":
			return [me("门口放着一双小小的雨靴，还有一篮刚捡的栗子。")]
		"door_Farmhouse":
			return [me("农家的门半掩着，桌上堆满了刚摘的苹果。")]
		"door_Windmill":
			return [me("风车吱呀吱呀地转着，磨坊里飘出新麦的香气。")]
		"door_BellTower":
			return [me("钟楼的门锁着。等古树亮起来的时候，钟声就会响起吧。")]
		"well":
			return [me("井水很清凉。水面映着橘色的天空，还有我的脸。")]
		"stall":
			return [me("摊位上摆着南瓜和苹果。老板好像去帮忙准备祭典了。")]
		"scarecrow":
			return [me("稻草人戴着一顶歪歪的帽子……总觉得它在对我笑。")]
		"altar":
			if flowers < total:
				return [info("古树前的供台。还差 [color=#ffb070]%d 朵[/color]橘灯花。" % (total - flowers), "供台")]
			return []
	return [me("……这里好像没有什么特别的。")]


static func offering() -> Array:
	return [me("古树啊……八朵橘灯花，我都带回来了。")]


static func finale() -> Array:
	return [
		me("……亮起来了。"),
		me("好漂亮……整个小镇都在发光。"),
		me("今年的秋灯祭，一定会很热闹吧。"),
	]


static func after_ending() -> Array:
	return [me("夜晚的小镇也很美呢。再四处走走吧。")]
