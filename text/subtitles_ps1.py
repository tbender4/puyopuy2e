"""PlayStation skit and ending voice subtitles (ps1_build -> ps1_subs). Same format as subtitles_en (the
SPEAKER (x, y) in Saturn pixels, used as is: the same 224-line picture); frames on the PS1 skit counter
0x800b1328 (XA track seconds t -> round(59.826 * t - 29.4)).

The PS1 re-recorded the voices: times come from the PS1 tracks (whisper, capture/ps1/xa_cues.py), wording is
Saturn's English where the PS1 Japanese means the same, new English where the PS1 adds or changes a line
(the demolog's PS1 text in the comment). Review notes: ps1/subtitles_review.md.
Frames R + f: on the counter restarted for ending 150's post-credit scene (track XA2_c7). A position y < 40 draws
the line there in SUBTITLES mode too (tools/ps1_subs.py TOP: ending 154's last lines, above the staff roll)."""

R = 0x8000  # tools/ps1_subs.py RESET

SUBTITLES = {
    0: [  # AUL_N XA9_c6
        (266, 404, (223, 115), 'You came all the way here? Bad luck for you.', 'You came all the way here?\nBad luck for you.'),  # opponent: ここへきてしまうとは運のないヤツめ。
        (408, 505, (223, 115), 'Ora! Ora! Oraaah!'),  # opponent: オラッ、オラッ、オラァァ！
        (528, 660, (95, 117), "Whoa, that's dangerous! How rude!", "Whoa, that's dangerous!\nHow rude!"),  # Arle: わわっ もう、あぶないよ。乱暴だなぁ。
        (712, 900, (223, 115), "Tch... Don't you mouth off to me!", "Tch... Don't you\nmouth off to me!"),  # opponent: くっ。なまいきなクチをたたきおって。
        (985, 1228, (223, 115), 'My claws will make you fall like petals\nin the Puyo Underworld!'),  # opponent: オレさまのツメでぷよぷよ地獄の花と散れい！
    ],
    2: [  # AUL_T XA2_c1
        (271, 430, (223, 115), 'Ora-ora-ora-oraaa...!'),  # opponent: オラオラオラオラァ～・・・！
        (432, 520, (95, 117), 'Wh-whoa!'),  # Arle: う、うわぁ！
        (1108, 1300, (95, 117), 'Wa-wa-wa-wa-wa-wa...'),  # Arle: あうあうあうあうあうあう…
        (1303, 1518, (223, 115), "Nicely dodged. But that's as far as you go.", "Nicely dodged.\nBut that's as far as you go."),  # opponent: よく避けたな だが、そこまでだ。
        (1594, 1656, (95, 117), 'Whoa!'),  # Arle: うわっ！
        (1694, 1945, (223, 115), "You see, I can read other people's minds.", "You see, I can read\nother people's minds."),  # opponent: オレさまは相手の心を読むことが出来るんだからな。
        (1969, 2150, (95, 117), "What?! That's cheating!"),  # Arle: なに、それぇ！そんなのズルイよぉ。
        (2195, 2258, (95, 117), 'Hey!'),  # Arle: ちょっとぉ！
        (2269, 2350, (223, 115), 'Hmm... Oho. I see.'),  # opponent: ふぅ～ん。ほーう。そうか。
        (2357, 2455, (95, 117), 'Hey, hey, hey!'),  # Arle: ちょっとちょっとちょっと！
        (2461, 2523, (223, 115), 'I get it!'),  # opponent: な～るほど。
        (2549, 2760, (223, 115), 'You want to battle me in the Puyo Underworld!', 'You want to battle\nme in the Puyo Underworld!'),  # opponent: お前は、ぷよぷよ地獄で勝負がしたいんだな！？
        (2940, 3083, (95, 117), "I wasn't thinking that at all!"),  # Arle: ぼくそんなコト思ってないよ！
        (3089, 3240, (223, 115), 'Enough back-talk! Here I come!', 'Enough back-talk!\nHere I come!'),  # opponent: え～い、つべこべぬかすな。ゆくぞっ！
    ],
    4: [  # BARO_N XA7_c4
        (267, 347, (200, 118), 'Meh!'),  # opponent: めぇ。
        (352, 466, (72, 118), 'Oh, how cute!'),  # Arle: あっかわい～。
        (514, 690, (200, 118), 'Meh, meh, meh-meh!'),  # opponent: めぇめぇめめぇ。
        (709, 806, (72, 118), 'Huh? What is it?'),  # Arle: えっ？なあに。
        (854, 1040, (200, 118), 'Meh-meeh! Meh, meh, meeh!'),  # opponent: めめぇ。めぇめぇめぇ！
        (1042, 1320, (72, 118), "Sorry, I can't tell what you're saying.", "Sorry, I can't tell\nwhat you're saying."),  # Arle: ゴメン。なんていってるのかわかんないよ。
        (1450, 1548, (200, 118), 'No good, meeh!'),  # opponent: だめだ めぇ。
        (1552, 1612, (72, 118), 'Hm?'),  # Arle: (？？？？)
    ],
    6: [  # BARO_T XA8_c2
        (266, 502, (95, 117), 'Whoa! A blatantly suspicious object!', 'Whoa! A blatantly\nsuspicious object!'),  # Arle: ややっ！あからさまに怪しい物体がっ。
        (545, 618, (224, 56), 'Meeh~'),  # opponent: めぇー (spectrogram-checked)
        (628, 694, (95, 117), 'I-it made a sound!'),  # Arle: なっ、鳴いた！
        (696, 840, (224, 56), 'Moo, moo, moo, moo~'),  # opponent: もぉー、もぉー、もぉー、もぉー
        (856, 934, (95, 117), 'It looks like a sheep...'),  # Arle: 見かけは羊。
        (938, 1200, (95, 117), 'B-but it goes "moo"... Wh-what are you?!', 'B-but it goes "moo"...\nWh-what are you?!'),  # Arle: で、でも『もぉー』って・・・。な、何者？
        (1226, 1396, (224, 56), 'Moo, moo, moo, moo, moo, moo!'),  # opponent: もぉー、もぉー、もぉー、もぉー、もぉー、もぉー！
        (1398, 1458, (224, 56), 'Moo?'),  # opponent: もっ？
        (1478, 1538, (95, 117), 'Hm?'),  # Arle: ん？
    ],
    8: [  # COCKA_N XA6_c4
        (396, 580, (95, 117), 'Is that my last opponent?'),  # Arle: あれが最後の相手・・・かな？ (spectrogram-checked)
        (756, 962, (95, 117), "Hey, aren't you too fat to fly?", "Hey, aren't you\ntoo fat to fly?"),  # Arle: ねえ、そんなに太ってたら飛べないんじゃない？
        (1036, 1142, (95, 117), 'Whoa! Ow, ow, ouch!'),  # Arle: うわぁ！あた、あた、あたた！ (EST: Saturn + 38)
        (1144, 1287, (95, 117), 'S-sorry, sorry, sorry!'),  # Arle: ご、ごめんなさいごめんなさいごめんなさーい！
        (1360, 1586, (95, 117), 'Ow, ow, ow! It hurts! Ow, ow, ow!'),  # Arle: あたっ、痛い痛い痛い、痛いよ痛い痛い痛い、痛い痛い痛いよぉー！
    ],
    10: [  # COCKA_T XA6_c0
        (418, 503, (95, 117), 'Wh-what is this?!'),  # Arle: な・・なにコレ！？ (spectrogram-checked)
        (505, 784, (95, 117), 'Wha?! Hey! Attacking out of nowhere? No fair!', 'Wha?! Hey! Attacking out\nof nowhere? No fair!'),  # Arle: えーっ！ちょっと～！いきなりなんて卑怯だよ～～！！ (spectrogram-checked)
        (786, 936, (95, 117), 'Waaah!'),  # Arle: わああ～！
        (938, 1122, (95, 117), 'Jeez! STOP!'),  # Arle: もーっ！ストーーップ！！
        (1124, 1415, (95, 117), 'Th-this calls for a Puyo Puyo battle. Right?', 'Th-this calls for a\nPuyo Puyo battle. Right?'),  # Arle: や、やっぱりココは、ぷよぷよで勝負しよう。ねっ？
        (1514, 1737, (95, 117), 'Eek! No more! Stop it!'),  # Arle: キャーッ！もういやーっ！ダメーッ！
        (1739, 1869, (95, 117), 'Cut it out already!'),  # Arle: もういい加減にしてーっ！
        (1871, 1950, (95, 117), 'No, no, no!'),  # Arle: やだやだやだ (heard; not in the demolog)
    ],
    12: [  # DRACO_N XA8_c6
        (266, 548, (95, 117), 'Hey, you! If I win our battle,\nyou have to let me through.'),  # Arle: そこのキミっ！勝負してぼくが勝ったら、ここを通してもらうよ。
        (584, 826, (229, 114), 'A battle? You mean a beauty contest?', 'A battle? You mean\na beauty contest?'),  # opponent: 勝負って・・・まさか美少女コンテスト？
        (854, 1099, (95, 117), 'Hmph, you think you can beat a cutie like me?', 'Hmph, you think you can\nbeat a cutie like me?'),  # Arle: ふふん。この可憐なぼくに勝てるとでも
        (1129, 1390, (95, 117), 'W-wait, no! The battle is in the Puyo Underworld!', 'W-wait, no! The battle\nis in the Puyo Underworld!'),  # Arle: ・・・って。ちっが～～～うっ。勝負はぷよぷよ地獄だいっ。
        (1421, 1482, (229, 114), 'Huh?'),  # opponent: あれ？
    ],
    14: [  # DRACO_T XA4_c0
        (456, 672, (271, 110), 'Today is the day we settle this.', 'Today is the day\nwe settle this.'),  # opponent: 今日という今日こそ、決着をつけるわよ。
        (689, 870, (95, 117), "Huh? Haven't you learned your lesson?", "Huh? Haven't you learned\nyour lesson?"),  # Arle: えーっ。まだこりてないの？
        (876, 960, (271, 110), 'Of course not. Hee hee!'),  # opponent: あたりまえよ。ふふふっ。
        (983, 1138, (271, 110), 'Now, change into your swimsuit.', 'Now, change into\nyour swimsuit.'),  # opponent: さあ、水着にきがえて。
        (1161, 1396, (95, 117), 'A-a swimsuit? Not the Puyo Underworld?', 'A-a swimsuit? Not\nthe Puyo Underworld?'),  # Arle: み、水着？ぷよぷよ地獄じゃないの？
        (1414, 1718, (271, 110), "I can't win at that, so we're having\na beauty contest instead!"),  # opponent: それじゃかなわないから、美少女コンテストで勝負しようってんじゃない。
        (1852, 2011, (95, 117), 'Whoa! Wait, wait!'),  # Arle: わ～～っ！待った待った。
        (1966, 2026, (271, 110), 'Look!'),  # opponent: ほら！
        (2013, 2127, (95, 117), 'Th-this really calls...'),  # Arle: こ、ここはやっぱりい！
        (2066, 2126, (271, 110), 'Look, look!'),  # opponent: ほら、ほら！
        (2131, 2224, (95, 117), '...for the Puyo Underworld!'),  # Arle: いや、ぷよぷよ地獄しかないって！
        (2222, 2282, (271, 110), 'Look!'),  # opponent: ほら！
        (2226, 2342, (95, 117), 'No, really!'),  # Arle: あ、いや、ほんとに！
    ],
    16: [  # DRAGO_N XAA_c6
        (385, 528, (127, 117), "That's dangerous! Stop it!"),  # Arle: あぶないじゃないか。やめてよっ。
        (653, 876, (127, 117), "If that's how you want it, take this!", "If that's how you want it,\ntake this!"),  # Arle: キミがそんなことするなら、ぼくはこうだ！
    ],
    18: [  # DRAGO_T XA8_c7: whisper heard nothing; times from the spectrogram + clipped whisper (capture/ps1/xa_clip.py)
        (293, 414, (95, 85), 'Wow! A dragon!'),  # Arle: わあ、ドラゴンだ。
        (426, 500, (223, 114), 'Rawr!'),  # opponent: がう～
        (521, 676, (95, 85), 'I can turn into a dragon too!'),  # Arle: ぼくもドラゴンになれるんだよ。
        (678, 745, (223, 114), 'Rawr?'),  # opponent: がう？
        (748, 883, (95, 85), 'Illusion!'),  # Arle: イリュージョンッ！
        (935, 1000, (95, 85), 'See?'),  # Arle: ほらね？
        (1016, 1094, (223, 114), 'Rawr-rawr!'),  # opponent: がうがうっ！
        (1098, 1270, (95, 85), 'What? You want to fight? Fine!', 'What? You want\nto fight? Fine!'),  # Arle: なに？やるっていうの。いいよ！
        (1296, 1356, (223, 114), 'Rawr!'),  # opponent: がう～っ！
        (1372, 1432, (223, 114), 'Rawr!'),  # opponent: がうっ。
        (1392, 1452, (95, 85), 'Rawr!'),  # Arle: がうっ。
    ],
    20: [  # FUFUF_N XA8_c4
        (265, 350, (223, 115), 'Fufu... so you came.'),  # opponent: ふふふ。きたのね
        (425, 520, (95, 117), 'Y-yes, I came...?'),  # Arle: きっきたけど。
        (600, 680, (223, 115), 'Fufufu.'),  # opponent: ふふふ。
        (707, 906, (95, 117), 'Wh-what?'),  # Arle: なっなあに。
        (965, 1235, (223, 115), "Fufu... so you're going."),  # opponent: ふふふ。いくのね
        (1250, 1330, (95, 117), 'Going where?'),  # Arle: どこへ？
        (1340, 1488, (223, 115), 'Fufufu.'),  # opponent: ふふふ。
    ],
    22: [  # FUFUF_T XA3_c4
        (429, 656, (223, 114), 'Fufu... are you buying?'),  # opponent: ふふふ 買うのな？
        (709, 900, (95, 117), 'Nope, not buying.'),  # Arle: ううん、買わない。
        (1019, 1296, (223, 114), 'Fufu... then what are you selling?', 'Fufu...\nthen what are you selling?'),  # opponent: ふふふ、なにを売るのかなぁ。
        (1344, 1574, (95, 117), 'Nope, not selling anything.'),  # Arle: ううん、なにも売らない。
        (1609, 1819, (223, 114), 'Then what did you come here for?', 'Then what did\nyou come here for?'),  # opponent: じゃ、なにしにきたのね？
        (1884, 2190, (95, 117), 'Fufufu... what did I come here for?', 'Fufufu...\nwhat did I come here for?'),  # Arle: ふふふ・・・なにをしにきたんでしょう？
        (2194, 2328, (223, 114), 'No copying me!'),  # opponent: マネはゆるさないのね！！
    ],
    24: [  # HARPY_N XA5_c5
        (270, 474, (223, 97), '~Harahore hirehare~'),  # opponent: はらほれひれはれ～♪
        (497, 602, (95, 117), "Hey, I'm coming through."),  # Arle: ねえ、ここ通るよ。
        (604, 740, (223, 97), '~Harahore hirehare~'),  # opponent: はらほれひれはれ～♪
        (742, 905, (95, 117), 'Are you listening?'),  # Arle: 聞いてる？ねえってば。
        (1010, 1195, (95, 117), 'As good as ever...'),  # Arle: 相変わらず、うまいなぁ。
        (1197, 1330, (95, 117), "I'm enchanted."),  # Arle: 聞きほれるよ。
        (1332, 1467, (223, 97), '~Harahore hirehare~'),  # opponent: はらほれひれはれ～♪
        (1469, 1623, (95, 117), 'So you CAN hear me!'),  # Arle: ちゃんと聞こえてんじゃないっ。
        (1625, 1664, (95, 117), 'Hey!'),  # Arle: ちょっと！
        (1664, 1789, (223, 97), '~Harahore~'),  # opponent: (歌い続ける)
        (1692, 1808, (95, 117), 'Listen when people talk to you!'),  # Arle: 人の話し聞こうよ。
        (1791, 1941, (223, 97), '~Hirehare~'),  # opponent: (歌い続ける)
        (1810, 1933, (95, 117), "You're tone-deaf!"),  # Arle: この音痴！
    ],
    26: [  # HARPY_T XA2_c6
        (270, 638, (223, 97), '~Harahore hirehare~'),  # opponent: は～ら～ほ～れ～ひ～れ～は～れ～♪
        (640, 700, (95, 117), 'Hold it.'),  # Arle: 待った
        (752, 860, (223, 97), 'What is it?'),  # opponent: なんですぅ？
        (880, 1275, (223, 97), 'I was singing so happily~'),  # opponent: 気持ちよーく歌ってたぁのぉにぃ～♪
        (1300, 1695, (95, 117), '~It may feel good to you~ but not to me!', '~It may feel good to you~\nbut not to me!'),  # Arle: キーミーはーよーくーてーもー♪ボクは良くないのっ
        (1730, 1862, (223, 97), 'B-but...'),  # opponent: そ、そんなあ～
        (1940, 2400, (223, 97), "~Then I'll make do with\nthe Puyo Underworld~"),  # opponent: じゃあ、ぷよぷよ地獄でガーマーンーすーるーでーすぅー♪
        (2439, 2614, (95, 117), 'Um... where are you going?'),  # Arle: あ、あの・・・どこへ行くんです？
    ],
    28: [  # INKYU_N XA4_c1
        (298, 368, (223, 115), 'Hi, honey.'),  # opponent: はーい、ハニー♥
        (370, 460, (223, 115), 'Honey...'),  # opponent: ハニー…。 (Incubus's low echo: pitch and spectrogram)
        (467, 576, (95, 117), 'Are you my third opponent?'),  # Arle: きみが三番手？
        (615, 803, (223, 115), "That's right. The one who charms every woman,", "That's right. The one\nwho charms every woman,"),  # opponent: そう。どんな女性でも虜にする、
        (828, 1033, (223, 115), 'the dream demon Incubus, is me.', 'the dream demon\nIncubus, is me.'),  # opponent: 夢魔・インキュバスとは私のことだ。
        (1084, 1250, (223, 115), 'Now you too will fall under my charm, miss.', 'Now you too will fall\nunder my charm, miss.'),  # opponent: お嬢さんもこれで、私の虜になるのだ。
        (1317, 1377, (223, 115), "Aren't you happy?"),  # opponent: 嬉しいだろう？
        (1416, 1498, (95, 117), 'Nope, not at all.'),  # Arle: いや、全然。
        (1500, 1672, (223, 115), "What? My good looks don't work on you?!", "What? My good looks\ndon't work on you?!"),  # opponent: なにっ？私の美形アタックが効かないというのか？
        (1674, 1836, (95, 117), 'Well, good looks like yours...'),  # Arle: だって、きみくらいの美形なら、
        (1838, 2044, (95, 117), "I'm sick of seeing them on Satan and Schezo.", "I'm sick of seeing them\non Satan and Schezo."),  # Arle: サタンやシェゾで見飽きてるもん。
        (2055, 2280, (223, 115), 'Tch... then be charmed by Puyo Puyo instead!', 'Tch... then be charmed\nby Puyo Puyo instead!'),  # opponent: くっ。それでは、ぷよぷよの虜になるがいい！
        (2285, 2345, (223, 115), 'Ouch!'),  # opponent: いてっ！
    ],
    30: [  # INKYU_T XA4_c6
        (295, 505, (95, 117), "Huh? Weren't you the one in Practice mode?", "Huh? Weren't you the one\nin Practice mode?"),  # Arle: あれ・・・？あなた、練習モードにいた人ね！
        (507, 737, (223, 115), 'Tut-tut-tut! That was my little brother.', 'Tut-tut-tut! That was\nmy little brother.'),  # opponent: チッチッチ！あれは弟なのだよ。
        (739, 966, (223, 115), "Normally, miss, I'd love to... your... and...", "Normally, miss,\nI'd love to... your... and..."),  # opponent: 本来ならばお嬢さんの『ピー』を『ガォー』したり
        (1001, 1061, (95, 117), 'Huh?'),  # Arle: えっ？
        (1135, 1302, (223, 115), '...while draining your life force, but...', '...while draining\nyour life force, but...'),  # opponent: 『パオーン』しながら精力を吸い取りたいところだが・・・。
        (1304, 1450, (95, 117), 'Eeh... B-but if you did that...', 'Eeh... B-but\nif you did that...'),  # Arle: えぇー・・・。だ、だってそんなことしたらぁー・・・。
        (1452, 1728, (223, 115), 'Right. Then this would be adults only.', 'Right. Then this would\nbe adults only.'),  # opponent: そう、18歳未満お断りになってしまうのだ。
        (1757, 1819, (223, 115), 'So...'),  # opponent: だから
        (1849, 1909, (95, 117), 'So?'),  # Arle: だから・・・・？
        (1920, 2113, (223, 115), "I'll drain your life force\nin the Puyo Underworld instead."),  # opponent: ぷよぷよ地獄で精気を吸うことにする。
        (2115, 2237, (95, 117), 'Phew, what a relief.'),  # Arle: ふぅ・・・よかったぁ・・・。
    ],
    32: [  # KETSY_N XA9_c7
        (268, 467, (202, 100), 'Nyanyanya! Nyanyanya!'),  # opponent: (声を揃えて)
        (491, 572, (72, 102), 'Wow, twins!'),  # Arle: わぁ、ふたごだ。
        (578, 751, (202, 100), "Let's battle, meow! Battle, meow!", "Let's battle, meow!\nBattle, meow!"),  # opponent: 勝負にゃあ
        (775, 883, (72, 102), 'S-sure, but with which of you?', 'S-sure,\nbut with which of you?'),  # Arle: いっいいけど。どっちと？
        (908, 1013, (202, 100), 'Me, meow! Me, meow!'),  # opponent: あたしだにゃん
        (1023, 1090, (72, 102), 'Which one, meow?'),  # Arle: どっちだにゃん？
        (1092, 1167, (202, 100), 'Nyan-nyan-nyan!'),  # opponent: (二匹で声揃えて)
    ],
    34: [  # KETSY_T XA4_c5
        (530, 755, (191, 115), 'I hate the cold, meow. Hate it, meow.', 'I hate the cold,\nmeow. Hate it, meow.'),  # opponent: 寒いのは、キライだにゃ～ん。
        (765, 990, (95, 117), "Yeah, I don't like the cold either.", "Yeah, I don't like\nthe cold either."),  # Arle: うんうん ぼくも寒いのはキライだ。
        (1036, 1380, (191, 115), 'But I love sleeping, meow! Love it, meow!', 'But I love sleeping,\nmeow! Love it, meow!'),  # opponent: でも・・眠るのは大好きだにゃあ。
        (1382, 1603, (95, 117), 'Right! Sleeping is pure bliss.', 'Right! Sleeping\nis pure bliss.'),  # Arle: そうそう。ねむってるときは幸せだよね。
        (1605, 1880, (191, 115), 'We get along, meow! Get along, meow!', 'We get along, meow!\nGet along, meow!'),  # opponent: あなたとは合うにゃあ。
        (1906, 2012, (191, 115), "Let's play Puyo Puyo together, meow!", "Let's play\nPuyo Puyo together, meow!"),  # opponent: 一緒にぷよぷよするにゃん。
        (2014, 2076, (191, 115), "Let's, meow!"),  # opponent: するにゃん！
        (2091, 2240, (191, 115), 'Nyanyanyan! Nyanyanyan!'),  # opponent: (声合わせる)
    ],
    36: [  # MAMON_N XA6_c5
        (396, 754, (95, 117), 'Whoa! An entrance this grand means\nthis has to be the final battle!'),  # Arle: はっ このものものしい登場のしかたは・・・いよいよラストバトルってことね。
        (764, 830, (223, 115), 'Gobe!'),  # opponent: ごべ。
        (871, 1062, (95, 117), "Huh? It isn't? That's weird..."),  # Arle: えっ？ちがうの？おっかしいな。
        (1086, 1330, (95, 117), 'You have such an evil face,\nI was sure...'),  # Arle: そんな凶悪な顔してるんだもん。ぼく、てっきり。
        (1349, 1495, (223, 115), 'Gobe, gobe, gobe...'),  # opponent: ごべ、ごべ、ごべ。
        (1497, 1606, (95, 117), "Ah! Ah! Don't cry!"),  # Arle: あっ、あっ、泣かないで～！
        (1608, 1760, (223, 115), 'Gobeeeeh!'),  # opponent: ごべえええええ。
    ],
    38: [  # MAMON_T XA4_c3
        (294, 595, (95, 117), "Wow, it's huge... A statue of a monster!", "Wow, it's huge...\nA statue of a monster!"),  # Arle: うわぁ、おっきい・・・まものの像だ。
        (625, 741, (95, 117), 'It looks just like the real thing.', 'It looks just like\nthe real thing.'),  # Arle: まるで本物みたい・・・。
        (810, 934, (95, 117), 'Amazing!'),  # Arle: すっごいなぁ。
        (973, 1168, (95, 117), 'Even the sharp claws and fur are there.', 'Even the sharp claws\nand fur are there.'),  # Arle: するどい爪や毛まで再現してあるよ
        (1218, 1418, (95, 117), 'This is some fine work.'),  # Arle: コレはいい仕事してるよね
        (1463, 1594, (95, 117), 'Ah, its eyes moved!', 'Ah,\nits eyes moved!'),  # Arle: あ、目が動いたっ！
        (1648, 1778, (95, 117), 'It even has gimmicks like that!', 'It even has\ngimmicks like that!'),  # Arle: あんなギミックまであるとは！
        (1780, 1841, (223, 115), 'Gobeeeh!'),  # opponent: ごべえええ！
        (1843, 1896, (95, 117), 'Wow, wow!'),  # Arle: すごいすごいっ！
        (1898, 2012, (95, 117), 'It even roars!'),  # Arle: おまけに鳴くなんて
        (2014, 2074, (223, 115), 'Gobeeeh...'),  # opponent: ごべぇぇぇぇ・・・
        (2076, 2282, (95, 117), 'Whoa! It was real?!'),  # Arle: わあっ！本物だったーっ！？
    ],
    40: [  # MASKD_N XA9_c0
        (354, 603, (223, 117), 'Hmph. Wandering into a place like this?\nYou must be quite the fool.'),  # opponent: ふむ。こんなところへ迷いこむとはなかなかとぼけたヤツだなぁ。
        (607, 689, (95, 117), 'Ehehe...'),  # Arle: えへへへ～。
        (707, 827, (223, 117), 'That was not a compliment.'),  # opponent: ほめたわけではないっ！
        (907, 1258, (223, 117), '...Very well. As a reward for coming this far,\nI shall show you my strength.'),  # opponent: まあよい。ここまできたほうびにわたしの強さをみせてやるっ！！
        (1262, 1419, (95, 117), "Whoa! C-could it be... you're..."),  # Arle: うわぁぁ！もしかして、あんた・・・！
    ],
    42: [  # MASKD_P XA2_c0
        (268, 330, (95, 117), 'Hm?!'),  # Arle: むっ！？
        (358, 478, (223, 117), 'My name is Masked Satan,'),  # opponent: わが名は、
        (528, 800, (223, 117), 'the prince of darkness\nwho rules this world of magic!'),  # opponent: この魔導の世界を司る闇の貴公子なり
        (868, 930, (95, 117), 'Excuse me?'),  # Arle: はい？
        (978, 1118, (95, 117), "Huh? Aren't you Satan?"),  # Arle: あっれ～、あんたサタンじゃないの？
        (1178, 1262, (223, 117), 'N-no! I am...'),  # opponent: ち、違う！私は・・・
        (1323, 1542, (223, 117), 'Masked...'),  # opponent: マ・ス・ク・ド
        (1544, 1640, (223, 117), '...Satan!'),  # opponent: サタンだ。
        (1882, 2011, (223, 117), "Stop looking at me like that. It's no use!", "Stop looking at me like that.\nIt's no use!"),  # opponent: やめろ、そんな眼差しで私を見ても無駄だゾ！
        (2037, 2185, (95, 117), 'Then take off that mask.'),  # Arle: それじゃ、その仮面取ってよ。
        (2310, 2370, (223, 117), 'Eh? What?'),  # opponent: え・・・？何？
        (2372, 2511, (95, 117), 'I said, take off the mask!'),  # Arle: かーめーん！取ってってば！
        (2636, 2852, (223, 117), 'Ha ha ha! You fell right into my trap!', 'Ha ha ha! You fell\nright into my trap!'),  # opponent: ハーッハッハ まんまと罠に掛かりおって！
        (2878, 3031, (223, 117), 'If you can beat me in the Puyo Underworld,', 'If you can beat\nme in the Puyo Underworld,'),  # opponent: この私にぷよぷよ地獄で勝つことができれば、
        (3058, 3258, (223, 117), "I'll take you on a scandalous date!", "I'll take you on a\nscandalous date!"),  # opponent: おまえとスキャンダラスなデートをしてやろうではないか
        (3260, 3412, (95, 117), 'Listen to me, would you?!'),  # Arle: 人の話を聞かんか～～～いっ！！
        (3414, 3545, (223, 117), 'Ha ha ha ha ha ha!'),  # opponent: ハハハハハハ！
    ],
    44: [  # MINIZ_N XAA_c7
        (264, 324, (95, 117), 'Hm?'),  # Arle: ？
        (382, 442, (223, 115), 'Ukeh?'),  # opponent: うけっ？
        (412, 472, (95, 117), 'Eek!'),  # Arle: げげげっ
        (539, 683, (223, 115), 'Ukeeeh! Ukeh!'),  # opponent: うけーーうけっ
        (737, 843, (95, 117), 'Ugh...'),  # Arle: うぅ・・・
    ],
    46: [  # MINIZ_T XA9_c4
        (305, 367, (233, 115), 'Here I come!'),  # opponent: いくぞーっ。
        (392, 486, (95, 117), 'All right, bring it!'),  # Arle: よーし、こい。
        (514, 576, (233, 115), 'Hyaaah!'),  # opponent: やあ～～～
        (578, 655, (95, 117), 'Ah! Look out!'),  # Arle: あ、危ない！
        (657, 720, (233, 115), 'Ukeh!'),  # opponent: うけっ！
        (775, 870, (95, 117), 'Whoa...'),  # Arle: うわぁ・・・
        (892, 1258, (95, 117), "Oh, fine. I'll wait,\nso hurry and gather up your body."),  # Arle: しょーがないな、待っててあげるから、はやく体を、あつめなよ。
        (1274, 1335, (233, 115), 'Ukeh!'),  # opponent: うけっ！
    ],
    48: [  # MINO_N XAA_c4
        (293, 380, (188, 104), 'Hnnngh!'),  # opponent: ふんぬ～～～っ。
        (418, 580, (72, 102), "Whoa! Y-you're really fired up...", "Whoa! Y-you're\nreally fired up..."),  # Arle: わっ ず、ずいぶんと力が入ってるなぁ。
        (820, 932, (188, 104), 'Hnnnnngh!!'),  # opponent: ふんぬ～～～～っ！！
        (943, 1060, (72, 102), "Waah... Th-that can't be good!", "Waah...\nTh-that can't be good!"),  # Arle: うわあ・・・。まっまずい。
    ],
    50: [  # MINO_T XA5_c3
        (355, 600, (223, 114), 'Hmm. Nothing beats a brand-new axe and nose ring.', 'Hmm. Nothing beats a\nbrand-new axe and nose ring.'),  # opponent: う～ん、やはりオノと鼻輪は新しい物に限るなあ
        (638, 916, (95, 117), "A n-nose ring?! You're into wearing those?!", "A n-nose ring?!\nYou're into wearing those?!"),  # Arle: は、鼻輪ぁ？キミ、そんなのつける趣味あったの？
        (1076, 1245, (223, 114), 'Wh-wh-when did you get behind me?!', 'Wh-wh-when did\nyou get behind me?!'),  # opponent: い、い、いつのまにワシの背後を・・・。
        (1260, 1494, (223, 114), 'The secret I kept even from Lady Rulue...', 'The secret I kept even\nfrom Lady Rulue...'),  # opponent: ルルーさまにも内緒にしていたヒミツを・・・
        (1526, 1838, (223, 114), "Now that you know it, you won't leave alive!", "Now that you know it,\nyou won't leave alive!"),  # opponent: ヒミツを知られたからには生かしておけん！
        (1840, 2148, (95, 117), 'Ahahaha! Nose ring, nose ring! Ahahaha!', 'Ahahaha! Nose ring,\nnose ring! Ahahaha!'),  # Arle: あはははは！鼻輪鼻輪！あはははは！
    ],
    52: [  # MOMOM_N XA5_c2
        (268, 589, (223, 121), "Mm, welcome~! What'll it be?"),  # opponent: んー、いらっしゃ～い。なに？
        (600, 706, (95, 117), "Oh, no, I'm not a customer..."),  # Arle: あっいや。ぼくはお客じゃ、ない・・・
        (708, 902, (223, 121), 'No window-shopping.'),  # opponent: ひやかしはだめ。
        (914, 1019, (223, 121), "You're bad for business."),  # opponent: 商売のじゃま。
        (1050, 1172, (95, 117), "Who's in whose way?"),  # Arle: じゃまはどっちだよ。
        (1191, 1327, (95, 117), 'Opening a shop in a place like this...', 'Opening a shop\nin a place like this...'),  # Arle: こんなとこにお店をだすなんて。
        (1373, 1660, (223, 121), 'Then... by Momomo Clan law,\nwe settle it with Puyo Puyo.'),  # opponent: じゃあ・・・ももも族のおきて ぷよぷよで勝負。
        (1715, 1798, (223, 121), 'If you win,'),  # opponent: あなたが勝てば、
        (1824, 1906, (223, 121), "I'll close up shop~."),  # opponent: 店をたたむよ。
        (1926, 2032, (95, 117), 'How does that follow...?'),  # Arle: なんで・・・そうなる・・・？
    ],
    54: [  # MOMOM_T XA3_c3
        (296, 508, (223, 122), 'Nngh... nngh... nngh...'),  # opponent: う～ん、う～～ん
        (510, 592, (95, 114), 'That looks heavy.'),  # Arle: 重そうだね。
        (594, 708, (95, 114), "I'll help you!"),  # Arle: 手伝ってあげるよ！
        (734, 888, (223, 122), 'Oh, how kind!'),  # opponent: おー、なんて親切ー。
        (943, 1085, (223, 122), 'Please take this Puyo bun as thanks.', 'Please take\nthis Puyo bun as thanks.'),  # opponent: お礼にこのぷよまんをー。
        (1087, 1270, (95, 114), "No, no, that's not why I helped.", "No, no,\nthat's not why I helped."),  # Arle: いいよいいよ！ぼく、そんなつもりじゃ・・・
        (1303, 1404, (223, 122), 'How modest!'),  # opponent: な、なんて奥ゆかしいー。
        (1450, 1660, (223, 122), 'Then how about this Puyo Underworld?', 'Then how about\nthis Puyo Underworld?'),  # opponent: じゃあー、この、ぷよぷよ地獄はー？
        (1757, 1960, (95, 114), 'P-p... Puyo Underworld?!'),  # Arle: ぷ、ぷ・・・ぷよぷよ地獄！？
        (2007, 2122, (223, 122), "It's something special. Really amazing.", "It's something special.\nReally amazing."),  # opponent: 一味違う、すごいの－。
        (2124, 2184, (95, 114), 'Mm-mm! Mm-mm! Mm-mm!'),  # Arle: ううん、ううん、ううん！
        (2194, 2366, (223, 122), "Go on, don't be shy. Here you go."),  # opponent: さあ、遠慮せずにー。どうぞー。
        (2368, 2472, (95, 114), 'Mm-mm! Mm-mm! Mm-mm! Mm-mm!'),  # Arle: ううん、ううん、ううん、ううん！
    ],
    56: [  # MUMMY_N XAA_c1
        (266, 430, (219, 109), 'Oh, you came at just the right time!', 'Oh, you came at just\nthe right time!'),  # opponent: おお、これはいいところに。
        (446, 515, (95, 117), "What's wrong?"),  # Arle: どうしたの？
        (530, 699, (219, 109), "I'm all tangled up in my bandages\nand I can't move!"),  # opponent: ホータイがからまって、動けないんだわさっ。
        (776, 874, (95, 117), "Th-that's so lame..."),  # Arle: カッカッコわるう
        (898, 958, (219, 109), 'Hmph!'),  # opponent: ふんっ！
        (981, 1034, (95, 117), 'Whoa?!'),  # Arle: わっ！？
        (1036, 1096, (219, 109), 'There, all better!'),  # opponent: これでOKだわさ
    ],
    58: [  # MUMMY_T XA5_c7
        (272, 470, (223, 114), 'Haaaaah!'),  # opponent: はーーああああーー！
        (482, 773, (95, 117), "Aaah! Wow! Such energy,\nand you're not even fighting!"),  # Arle: あああ！すごい 戦ってないのに なんて気なの。
        (797, 962, (223, 114), 'This is only the beginning!'),  # opponent: こんなの まだまだ 序の口だわさ！
        (1007, 1101, (223, 114), 'Haaaah!'),  # opponent: はあぁぁぁぁ！
        (1103, 1205, (95, 117), 'Wow, wow, wow, wow!'),  # Arle: すごーい、すごい すごい、すごーい！
        (1212, 1265, (223, 114), 'Hah!'),  # opponent: はあっ！
        (1267, 1470, (95, 117), 'Ah! Your energy fizzled out!'),  # Arle: あっ。気が すっぽ抜けた。
        (1504, 1662, (223, 114), 'W-well, that happens all the time!', 'W-well,\nthat happens all the time!'),  # opponent: ま、まあ よくあることだわさ。
        (1742, 1880, (223, 114), "I'll pull myself together. Now let's battle...", "I'll pull myself together.\nNow let's battle..."),  # opponent: 気をとりなおして、勝負！
        (1924, 1987, (223, 114), '...I say!'),  # opponent: (包帯が再び落ちる)だわさ。
    ],
    60: [  # NASU_N XA8_c5
        (265, 634, (95, 117), "Lucky! Nobody's here!\nThen I'll just go on through!"),  # Arle: ラッキー誰もいないよ。じゃあここは遠慮なく・・・。
        (660, 733, (223, 115), 'Naaasu!'),  # opponent: な～～～～～すっ
        (753, 976, (95, 117), 'Whoa! That goofy cry...'),  # Arle: はっ このマヌケなさけび声は
        (1015, 1076, (95, 117), '...Nasu!'),  # Arle: ナス！
        (1078, 1324, (95, 117), 'Ouch! Ow, that hurts! What was that for?', 'Ouch! Ow, that hurts!\nWhat was that for?'),  # Arle: あいたっ！いった～～いなぁもう。いきなりなにすんのっ。
        (1333, 1498, (223, 115), 'No comment, naaasu!'),  # opponent: いうことなぁぁぁす！！
    ],
    62: [  # NASU_T XA7_c0
        (263, 347, (223, 115), 'Lame-brain, naaasu!'),  # opponent: おたんこなあぁっす！
        (358, 601, (95, 117), 'There you are! I was looking for you.', 'There you are!\nI was looking for you.'),  # Arle: 現れたね！キミを探してたんだよ。
        (633, 695, (223, 115), 'Nasu? Nasu?'),  # opponent: なす？なす？
        (697, 1002, (95, 117), 'I powered up my Fire spell just for today.', 'I powered up my Fire\nspell just for today.'),  # Arle: この日のために、ファイヤーの呪文の火力を上げておいたんだ。
        (1078, 1298, (95, 117), 'You have to roast them nice and crispy.', 'You have to roast\nthem nice and crispy.'),  # Arle: やっぱり強火でこんがりと焼かないとね。
        (1328, 1390, (223, 115), 'Nasu?! Nasu?!'),  # opponent: なす！？なす！？
        (1392, 1586, (95, 117), 'Now, be a grilled eggplant for me!', 'Now, be a grilled\neggplant for me!'),  # Arle: さあ、ぼくのために焼きナスになってよ！
        (1599, 1704, (223, 115), 'D-dummy, naaasu!'),  # opponent: ぼ、ぼけなあぁすっ！
    ],
    64: [  # NOHOH_N XAA_c5
        (268, 379, (223, 114), 'Nohohoho!'),  # opponent: のっほっほ～～っ。
        (408, 512, (95, 117), "What's that supposed to be?"),  # Arle: それ、何のまね？
        (520, 599, (223, 114), 'Nohoho.'),  # opponent: (舌を出す)
        (601, 718, (95, 117), "Ew, that's gross!"),  # Arle: もうっ、ばっちいなあ。
        (748, 827, (223, 114), 'Nohoho.'),  # opponent: のほほ、
        (829, 960, (223, 114), 'Leave me alone. I hate nosy people.', 'Leave me alone.\nI hate nosy people.'),  # opponent: ほっといて。うるさい人はキライじゃ。
    ],
    66: [  # NOHOH_T XA4_c4
        (266, 326, (251, 114), 'Heh heh.'),  # opponent: ふふっ
        (345, 442, (251, 114), 'Nohohohoho!'),  # opponent: のほほほほほっ。
        (444, 516, (95, 117), 'What, out of nowhere?'),  # Arle: 何いきなり？
        (522, 582, (251, 114), 'Nohoho.'),  # opponent: のほほっ
        (616, 704, (251, 114), "It's a se-cret."),  # opponent: ヒ・ミ・ツ。
        (788, 940, (95, 117), "Ugh, now I'm curious."),  # Arle: う～気になるぅ。
        (960, 1050, (95, 117), 'Why were you laughing?'),  # Arle: なんで笑ってたの？
        (1058, 1125, (95, 117), 'Tell me!'),  # Arle: 教えてよー
        (1176, 1236, (251, 114), 'Nope.'),  # opponent: ダメ。
        (1238, 1288, (95, 117), 'Meanie!'),  # Arle: ケチ。
        (1288, 1348, (251, 114), 'Nohoho.'),  # opponent: のほほ、
        (1360, 1450, (251, 114), 'Oh, all right.'),  # opponent: 仕方ないのぉ。
        (1452, 1582, (251, 114), "I'll tell you just a little."),  # opponent: ちょっとだけ、教えちゃる。
        (1588, 1668, (95, 117), 'What is it? What is it?'),  # Arle: なんなの？なんなの！？
        (1700, 1760, (251, 114), 'Nohoho...'),  # opponent: のほほっ。
        (1772, 1885, (251, 114), '...the Puyo Underworld!'),  # opponent: ぷよぷよ地獄！
        (1889, 2050, (251, 114), 'Nohohohoho, nohohoho...'),  # opponent: の～ほほほほっ、のほほほほ・・・
        (2052, 2262, (95, 117), 'Wh-why laugh about the Puyo Underworld?!', 'Wh-why laugh about\nthe Puyo Underworld?!'),  # Arle: な、なんでぷよぷよ地獄で笑う？！
    ],
    68: [  # NOMI_N XAA_c0
        (268, 436, (95, 117), "Huh? Nobody's here."),  # Arle: あれっ？誰もいないや。
        (440, 546, (212, 140), 'Boing-boing! Boing-boing!'),  # opponent: ぴょんぴょん、ぴょんぴょん
        (548, 650, (95, 117), 'Hellooo?'),  # Arle: もしも～し。
        (650, 780, (212, 140), 'Boing-boing! Boing! Boing!'),  # opponent: ぴょんぴょん、ぴょん、ぴょん
        (800, 940, (95, 117), "Then I'll slip through while I can.", "Then I'll slip\nthrough while I can."),  # Arle: だったら、いまのうちに・・・
        (945, 1005, (212, 140), 'Boing-boing-boing-boing-boing!'),  # opponent: ぴょんぴょんぴょんぴょんぴょん！
        (975, 1100, (95, 117), 'Waaah!'),  # Arle: わぁぁぁぁっっ
    ],
    70: [  # NOMI_T XA9_c5
        (294, 446, (95, 117), 'I-is anyone here?'),  # Arle: こ、ここにいるぅ？
        (458, 518, (185, 140), 'Boing!'),  # opponent: ぴょん！
        (520, 700, (95, 117), 'Oh! You really are there!', 'Oh! You really\nare there!'),  # Arle: おお！！確かにここにいる！
        (728, 840, (95, 117), '...Looks like it?'),  # Arle: ・・・みたいだね？
        (858, 930, (185, 140), 'Boing! Boing!'),  # opponent: ぴょん！ぴょん！
        (960, 1022, (95, 117), "You're there, you're there!", "You're there,\nyou're there!"),  # Arle: ん！いるいる！！
        (1024, 1128, (95, 117), "You're really there this time!", "You're really\nthere this time!"),  # Arle: これはホントにいる！！
        (1158, 1240, (95, 117), '...maybe...'),  # Arle: ・・・・かも・・・
        (1190, 1250, (185, 140), 'Boooing...'),  # opponent: ぴょーん・・・。
    ],
    72: [  # OOKAM_N XA3_c1 (the PS1 demolog lists this skit under Tuu)
        (268, 530, (223, 117), "I'm your first opponent, the wolfman!", "I'm your first opponent,\nthe wolfman!"),  # opponent: オイラが、一番手のおおかみおとこなんですよ！
        (590, 742, (223, 117), 'Scary, right? Garooo!'),  # opponent: 怖いでしょ？ガルーッ！！
        (808, 870, (95, 117), 'Not at all.'),  # Arle: ぜ～んぜん。
        (1000, 1262, (223, 117), "Ah, it's fine. Nobody's ever scared of me.", "Ah, it's fine.\nNobody's ever scared of me."),  # opponent: いいんです・・・どーせオイラは・・・
        (1342, 1582, (95, 117), "Never mind that. We're playing Puyo Puyo, right?", "Never mind that. We're\nplaying Puyo Puyo, right?"),  # Arle: そんなコトより、ぷよぷよするんでしょ？
        (1588, 1838, (223, 117), 'N-n-never mind that? How mean!', 'N-n-never mind that?\nHow mean!'),  # opponent: そ・そ・そんなコトとはヒドイじゃないですか～！！
        (1870, 1946, (223, 117), 'Garooo!'),  # opponent: ガルーッ！
        (1950, 2120, (95, 117), "Acting tough doesn't scare me.", "Acting tough\ndoesn't scare me."),  # Arle: 凄んでも怖くないよぉ。
    ],
    74: [  # OOKAM_T XA4_c7 (the PS1 demolog lists this skit under Practice)
        (264, 371, (223, 116), 'Awoooo!'),  # opponent: ウォーーーン！
        (373, 642, (95, 117), 'Oh! A wolf is howling.'),  # Arle: おおっ、オオカミが遠吠えをしている。
        (680, 740, (223, 116), 'Awoo?'),  # opponent: ワォン？
        (690, 761, (95, 117), 'Whoa!!'),  # Arle: うわぁ！！
        (763, 1186, (223, 116), "Now that you know who I really am,\nI can't let you live!"),  # opponent: おいらの正体を知ったからには生かしてはおけないですよ！
        (1391, 1760, (95, 117), "Um... your face is still a wolf's.", "Um... your face\nis still a wolf's."),  # Arle: あのぉ・・・顔がオオカミのままなんですけど・・・
    ],
    76: [  # PAKIS_N XA7_c6
        (266, 652, (227, 114), "Welcome~! My first customer in ages!\nI'm so happy!"),  # opponent: いらっしゃり～の。ひさびさのお客さん。うれしぃ～のぉ。
        (660, 875, (95, 117), "Don't get too excited..."),  # Arle: よろこばれても困るなぁ・・・・
        (890, 1162, (227, 114), 'Play Puyo Puyo with me!'),  # opponent: 一緒にぷよぷよしてほし～のぉ。
        (1198, 1458, (95, 117), 'Oh, fine. Sure.'),  # Arle: んも～～。しかたないなぁ。いいよ。
        (1472, 1604, (227, 114), 'Thank you!'),  # opponent: ありがた～なぁ。
    ],
    78: [  # PAKIS_T XA6_c1
        (272, 388, (223, 114), 'Ta-da!'),  # opponent: じゃーん。
        (392, 592, (95, 117), "Ooh! Isn't that the legendary Uranos Staff?!", "Ooh! Isn't that the\nlegendary Uranos Staff?!"),  # Arle: おおっ、それは伝説のウラノススタッフでは！？
        (606, 704, (95, 117), 'I-I want it!'),  # Arle: ほ、欲しい～！
        (722, 812, (95, 117), 'Hey, hey, how much is it?'),  # Arle: ねえねえ、いくらなの？
        (846, 906, (223, 114), 'Hm?'),  # opponent: ん？
        (916, 1006, (223, 114), 'Lend me your ear.'),  # opponent: 耳を貸しーの。
        (1010, 1084, (95, 117), 'Okay, okay. And?'),  # Arle: はいはい。それで？
        (1128, 1316, (223, 114), 'This-no, that-no, so-no, such-no.'),  # opponent: しーの、どーの、こーの、そーの。
        (1358, 1532, (95, 117), 'Huh? The Puyo Underworld?'),  # Arle: は？ぷよぷよ地獄？
        (1593, 1785, (95, 117), "That's a currency I've never heard of...", "That's a currency\nI've never heard of..."),  # Arle: 聞いたこともないお金の単位だなあ・・・
        (1787, 1860, (223, 114), 'Quit playing dumb!'),  # opponent: ボケはやめーのっ！
        (1862, 1922, (95, 117), 'Eek!'),  # Arle: きゃあっ！
    ],
    80: [  # PANO_N XA7_c7
        (348, 560, (95, 117), "What's this? How annoying!"),  # Arle: 何コレ？うっと～しいなぁ。
        (660, 782, (223, 114), "How rude! That's my flute!"),  # opponent: 失礼なっぼくの笛の音だぞ。
        (800, 866, (95, 117), 'That?'),  # Arle: これが？
        (890, 1074, (95, 117), 'It just looks like flies buzzing around.', 'It just looks like\nflies buzzing around.'),  # Arle: ハエが飛んでるようにしか見えないけど・・・。
        (1080, 1150, (223, 114), 'Whaaat?'),  # opponent: なにいっ
        (1160, 1362, (223, 114), "Someone who doesn't get art, like you...", "Someone who doesn't\nget art, like you..."),  # opponent: おまえみたいな芸術のわからないヤツなんか
        (1370, 1486, (223, 114), '...gets this! And this! And this!'),  # opponent: こうだっ こうだっ こうだっ (one SPEAKER line: room)
        (1496, 1562, (95, 117), 'Ow, ow, that hurts!'),  # Arle: イタ、イタ、いたいよー
    ],
    82: [  # PANO_T XA3_c5
        (419, 640, (95, 117), "Wh-what's this melody...?"),  # Arle: う、この メロディー、はァ～～～！！！
        (642, 953, (223, 114), "Hear my magic flute,\nand you can't help doing a goofy dance!"),  # opponent: この魔法の笛の音を聞くと、マヌケな踊りをせずにはいられないだろー。
        (1004, 1251, (95, 117), 'Nooo! Not this dance!'),  # Arle: イヤだー、こんなおどりはーーっ
        (1253, 1342, (95, 117), 'Yeeek!'),  # Arle: うひゃー！
        (1412, 1472, (95, 117), 'Heave-ho!'),  # Arle: あヨイショ♪
        (1474, 1880, (223, 114), 'Ahahaha! How goofy! Ahahaha...'),  # opponent: ぷ。あーはっはっは！なんてマヌケなんだーー！！あははははは…
        (1884, 1990, (95, 117), 'Ah! The music stopped!'),  # Arle: はっ！音がやんだ！
        (1993, 2230, (95, 117), "Now's my chance! On to the Puyo Underworld!", "Now's my chance!\nOn to the Puyo Underworld!"),  # Arle: 今のうちに ぷよぷよ地獄に なだれこむしかない！
    ],
    84: [  # PARAR_N XA7_c2
        (270, 412, (95, 117), 'Are you the last one on this floor?', 'Are you the last\none on this floor?'),  # Arle: キミがこの階の最後のヒト？
        (452, 512, (223, 114), 'Right.'),  # opponent: うん。
        (548, 760, (95, 117), "You don't look very strong..."),  # Arle: あんまり強そ～にはみえないなぁ・・・。
        (804, 844, (223, 114), 'Right.'),  # opponent: うん。
        (846, 1012, (95, 117), "But maybe you're actually super strong!", "But maybe you're\nactually super strong!"),  # Arle: でも、ホントはとんでもなく強いとか。
        (1060, 1122, (223, 114), 'Right.'),  # opponent: うん。
        (1135, 1352, (95, 117), "Or that's a bluff, and you're weak after all?", "Or that's a bluff,\nand you're weak after all?"),  # Arle: と思わせといてじつはやっぱり弱いとか・・・。
        (1386, 1500, (223, 114), 'Right, right, right, right...'),  # opponent: うん、うん、うん、うん・・・
        (1526, 1660, (95, 117), '...Which is it?!'),  # Arle: ・・・どっちなんだよぅ。
        (1664, 1764, (223, 114), 'Right, right.'),  # opponent: (うん、うん)
    ],
    86: [  # PARAR_T XA5_c4 (the PS1 rewrote this skit; Saturn's text does not apply)
        (264, 412, (199, 115), '~Parara, parara, pararaa~'),  # opponent: パ～ララ、パララ パ～ララ～♪
        (426, 578, (95, 117), "You're always so cheerful.", "You're always\nso cheerful."),  # Arle: いつも陽気だなぁ キミは
        (590, 650, (199, 115), 'Pa?'),  # opponent: パ？
        (760, 968, (199, 115), 'Hmmm~ Want to get cheerful too, customer?', 'Hmmm~ Want to get\ncheerful too, customer?'),  # opponent: ん～ん、お客さんも、一緒に陽気になりやすかい？
        (1004, 1064, (95, 117), 'How?'),  # Arle: どうやって？
        (1100, 1250, (199, 115), 'Like thiiis!'),  # opponent: そいつは、こうやってぇー！
        (1258, 1350, (95, 117), 'Ah, ah.'),  # Arle: あ、あ。
        (1385, 1505, (199, 115), 'Hnnnn...'),  # opponent: うーーーん
        (1530, 1656, (199, 115), "That'll cheer you right up!", "That'll cheer\nyou right up!"),  # opponent: こいつで陽気になれるぜい！
        (1676, 1892, (95, 117), 'Wah! Wah-wah-wah... Waaah!'),  # Arle: わぁ わぁわぁわぁ・・・ わああーっ
        (1940, 2000, (199, 115), 'Parara?'),  # opponent: パララ？
    ],
    88: [  # RULUE_N XA7_c3
        (274, 513, (95, 117), 'Huh, Rulue? What are you doing here?', 'Huh, Rulue?\nWhat are you doing here?'),  # Arle: あれ？ルルーじゃない。どうしてこんなとこに？
        (551, 642, (223, 117), "That's my line."),  # opponent: それはこっちのセリフだわ。
        (696, 932, (223, 117), "To think someone besides me\nfound out the tower's secret!"),  # opponent: まさか私のほかにこの塔の秘密に気づいた者がいるなんて・・・
        (985, 1164, (95, 117), "The tower's secret? What's that?", "The tower's secret?\nWhat's that?"),  # Arle: 塔の秘密？何それ？
        (1179, 1366, (223, 117), 'Hmph. As good at playing dumb as ever.', 'Hmph. As good\nat playing dumb as ever.'),  # opponent: フン。相変わらずとぼけるのがうまいわね。
        (1406, 1623, (223, 117), 'But how long can you keep that up\nagainst me?'),  # opponent: でもこの私を相手にどこまでシラをきり通せるかしらっ！
    ],
    90: [  # RULUE_T XA5_c0
        (275, 453, (231, 114), 'I am one who has mastered the fist.', 'I am one who has\nmastered the fist.'),  # opponent: 私は、拳を極めし者なのっ！
        (455, 554, (95, 114), 'Uh-huh, and?'),  # Arle: うんうん、それで？
        (556, 895, (231, 114), "If things were as they should be,\nI'd reign as the strongest fighting queen!"),  # opponent: 世が世なら、最強の格闘女王として君臨しているはずなのよ。
        (897, 972, (95, 114), 'Wh-wow!'),  # Arle: な、なんと！
        (974, 1059, (95, 114), 'And then? And then?'),  # Arle: それからそれから？
        (1103, 1204, (231, 114), 'And yet...'),  # opponent: それなのにぃ…。
        (1208, 1416, (231, 114), 'why am I in the Puyo Underworld?!', 'why am I in the\nPuyo Underworld?!'),  # opponent: なんでぷよぷよ地獄なのっ？
        (1443, 1506, (231, 114), 'Whyyy?!'),  # opponent: なの～！？
        (1548, 1588, (231, 114), 'Whyyyy?!'),  # opponent: なの～～！？
        (1590, 1684, (95, 114), 'Whoa!'),  # Arle: うわぁ！ (EST: before the heard line)
        (1686, 1844, (95, 114), "Th-there's nothing anyone can do about that!", "Th-there's nothing anyone\ncan do about that!"),  # Arle: こ、こればっかりはど、どうしようもないよ！
        (1846, 1941, (95, 114), "Y-you'll just have to give up..."),  # Arle: あ、諦めるしか・・・
        (1999, 2072, (231, 114), 'No waaay...!'),  # opponent: そんなぁ～・・・！
    ],
    92: [  # SAMUR_N XA6_c6
        (270, 446, (223, 115), 'I am Samurai Mole, a warrior.'),  # opponent: 拙者はサムライモール。武士でござる。
        (472, 614, (95, 117), 'Uh... is that so, forsooth?'),  # Arle: はあ、そうでござるか・・・
        (655, 770, (223, 115), 'And what is your name?'),  # opponent: して、おぬしの名は？
        (784, 955, (95, 117), "Me? I'm Arle."),  # Arle: ぼく？ぼくはアルルだよ。
        (985, 1142, (223, 115), 'Oh, so you are the one!'),  # opponent: おぉ、おぬしがそうでござったか
        (1146, 1206, (95, 117), 'Uh, n-nice to meet you.'),  # Arle: ど、どうも
        (1242, 1484, (223, 115), 'I bear you no grudge, but duty calls.', 'I bear you no grudge,\nbut duty calls.'),  # opponent: おぬしには恨みはござらぬが、これも浮き世の義理。
        (1540, 1736, (223, 115), 'Now, face me in a fair fight!'),  # opponent: いざ、じんじょうに勝負されよ
    ],
    94: [  # SAMUR_T XA3_c2
        (240, 461, (223, 117), 'Ugh... ugh...'),  # opponent: うーーっ。うーーっ。
        (480, 636, (95, 117), "Huh? What's wrong?"),  # Arle: あれ、どーしたの。
        (718, 907, (223, 117), 'I-I am starving...'),  # opponent: は、腹がへっているのでござる…。
        (972, 1222, (223, 117), 'Sorry, but could you shout out loud for me?', 'Sorry, but could\nyou shout out loud for me?'),  # opponent: す、すまぬが、大声を出しては、もらえぬか？
        (1336, 1396, (95, 117), 'Sure, I guess.'),  # Arle: べつに いいけど。
        (1520, 1584, (95, 117), 'WAAAH!'),  # Arle: わあっっ！！ (spectrogram-checked)
        (1865, 2112, (223, 117), 'Mm, your voice is quite delicious.', 'Mm, your voice\nis quite delicious.'),  # opponent: うむ。おぬしの声は、なかなか美味でござるな。
        (2211, 2400, (223, 117), "Now that I've had my meal,"),  # opponent: さて、腹ごしらえもすんだでござるし、
        (2419, 2534, (223, 117), 'let us battle at once!'),  # opponent: さっそく勝負とまいろうか！
    ],
    96: [  # SASOR_N XA8_c1
        (290, 499, (223, 114), 'Well, well, you made it this far.', 'Well, well,\nyou made it this far.'),  # opponent: いや、あんさんよおここまでこられましたなぁ。
        (506, 708, (95, 117), "Uh, you're... Sasori Man, right?"),  # Arle: あー、キミは、たしか・・・さそりまんだったっけ？
        (712, 943, (223, 114), 'Oh, you remembered me? How nice!', 'Oh, you remembered me?\nHow nice!'),  # opponent: いやあ、おぼえといてくれたんですか。うれしいなぁ。
        (975, 1305, (223, 114), "Sorry to trouble you when you're tired,\nbut you'll have to fight me."),  # opponent: さて、疲れてはるとこ、ほんま申し訳ないんですけどわてと戦ってもらいます。
        (1350, 1468, (223, 114), 'Here I go!'),  # opponent: ほないきまっせ～～っ。
        (1480, 1540, (95, 117), 'All right!'),  # Arle: よっしゃ！
    ],
    98: [  # SASOR_T XA3_c7
        (268, 372, (95, 117), 'Oh, long time no see!'),  # Arle: あ！久しぶり。
        (402, 441, (223, 114), 'Well, hello there!'),  # opponent: こりゃどうも。
        (443, 667, (223, 114), 'Still raking it in, I see. Good for you!', 'Still raking it in,\nI see. Good for you!'),  # opponent: 相変わらずもうかっとるようで、結構ですなあ～！
        (682, 812, (95, 117), 'N-not really...'),  # Arle: そ、そーでもないんだけどな。
        (816, 1080, (223, 114), 'No, no, no, I know full well how strong you are.', 'No, no, no, I know full\nwell how strong you are.'),  # opponent: いやいやいや、あんさんがお強いのはホンマよぉ～わかってます。
        (1112, 1240, (223, 114), "I'm no match for you."),  # opponent: もぉワテではかないまへんわ。
        (1244, 1388, (223, 114), 'Please, go on ahead.'),  # opponent: ささ、お先にお進みください。
        (1394, 1494, (95, 117), 'Huh? Really?'),  # Arle: え！？いいの？
        (1504, 1574, (223, 114), 'Go on, after you.'),  # opponent: ささっ、どうぞどうぞ。
        (1580, 1898, (95, 117), "Hmm... but it feels like something's missing...", "Hmm... but it feels like\nsomething's missing..."),  # Arle: う～ん・・・でもなんだか物足りないなあ。
        (1912, 2004, (223, 114), 'No, really, just go on through.'),  # opponent: いや、ホンマもう通ったってや。
        (2008, 2140, (95, 117), 'I really have to battle!'),  # Arle: やっぱり勝負はしなくっちゃ！
        (2168, 2320, (223, 114), "Aw, you're killing me over here!", "Aw, you're killing\nme over here!"),  # opponent: えぇ～っ そんな殺生な～！！
    ],
    100: [  # SATAN_N XA2_c5
        (266, 434, (95, 117), 'Eek! S-Satan!'),  # Arle: げげげっ。サ、サタン！
        (520, 820, (223, 119), 'I knew if I waited at the top of the tower,\nyou would come!'),  # opponent: 塔の最上階にいればかならずおまえがくると思っていたぞ。
        (895, 955, (95, 117), 'Wh-why?'),  # Arle: なっなんで？
        (935, 1263, (223, 119), 'Because smoke and... you know who\nalways rise to high places.'),  # opponent: なんとかと煙は高いところに登るものだからな。
        (1278, 1470, (95, 117), "Hey, hey, hey! What's that supposed to mean?!", "Hey, hey, hey! What's\nthat supposed to mean?!"),  # Arle: ちょっとちょっとちょっとぉ！それ、ど～ゆう意味。
        (1518, 1680, (95, 117), 'Enough talk! Bring it on!'),  # Arle: ごたくはいいから、かかってきなさい。
        (1806, 2304, (223, 119), "Very well. If I win,\nit's a honeymoon under the stars for us!"),  # opponent: よかろう。わたしが勝利したならば、おまえとふたりで星空のハネムーンだ。
        (2310, 2505, (95, 117), 'H-honeymoon?!'),  # Arle: ハ、ハネムーン、だぁ？
        (2601, 2750, (223, 119), 'Here I come!'),  # opponent: さあ。ゆくぞっ。
    ],
    102: [  # SATAN_T XA1_c5
        (268, 650, (223, 117), 'Impressive. So you finally reached the top floor.', 'Impressive. So you finally\nreached the top floor.'),  # opponent: ほう、さすがだな ついにこの最上階までやってきたか
        (735, 910, (223, 117), 'Now I want to make you mine even more!', 'Now I want to make\nyou mine even more!'),  # opponent: ますますお前を我がものにしたくなったぞ！
        (942, 1168, (95, 117), 'Th-this voice, these lines...'),  # Arle: こ、この声このセリフ・・・
        (1172, 1341, (95, 117), 'C-could it be... Satan?'),  # Arle: ま、まさかサタンなの？
        (1420, 1704, (223, 117), "No, you're wrong. I am..."),  # opponent: いや、ちがうな！私は・・・
        (1706, 1786, (223, 117), 'Santa!'),  # opponent: サンタだっ！
        (1945, 2095, (223, 117), 'Well? Do you want it?'),  # opponent: どうだ、欲しいか？
        (2200, 2360, (223, 117), 'Ah... ah... aaah...'),  # opponent: あ、あ、あ～～～
        (2455, 2608, (95, 117), 'Wh-what a lame joke.'),  # Arle: な、なんてしょーもない・・・
        (2690, 2968, (223, 117), 'And I even had this costume made\nfor my best gag...'),  # opponent: 特注の衣装まで使ったとっておきのギャグだったのだが・・・
        (3006, 3160, (95, 117), 'Yeah, yeah, I get it, I get it!'),  # Arle: はいはい、わかったわかった！
        (3190, 3464, (95, 117), "Just whip that thing off\nand let's go battle. Okay?"),  # Arle: そんなのはパパーッと脱いじゃって、さっさと勝負に行こ！ねっ？
        (3598, 3961, (223, 117), "The gag fell flat,\nbut my state-of-the-art Puyo Underworld won't!"),  # opponent: ギャグは不発に終わったが、この最新鋭のぷよぷよ地獄は、そうは行かんぞ
        (3998, 4075, (223, 117), 'Take this!'),  # opponent: くらえっ！！
    ],
    104: [  # SHEZO_N XA2_c4
        (380, 520, (231, 116), "Heh heh... I've been waiting for you.", "Heh heh...\nI've been waiting for you."),  # opponent: フフフ、待っていたぞ。
        (472, 556, (95, 117), 'Y-you again?!'),  # Arle: ま、またキミなの。
        (586, 769, (231, 116), 'Coming all this way for me,\nthe great Schezo Wegey...'),  # opponent: このシェゾ・ウィグィィさまのために、ここまでやってくるとは
        (850, 945, (231, 116), 'Heh. How adorable.'),  # opponent: フッ。かわいいヤツよ。
        (968, 1090, (95, 117), "Aren't you getting the wrong idea?", "Aren't you getting\nthe wrong idea?"),  # Arle: 何かカンちがいしてるんじゃない？
        (1100, 1243, (231, 116), 'Come now, no need to be shy.'),  # opponent: やれやれ。テレることはないぞ。
        (1312, 1604, (231, 116), "After all, it's just you and me here.", "After all,\nit's just you and me here."),  # opponent: いまここにはオレ様とおまえしかいないのだからな。フフフ・・・。
        (1676, 1900, (95, 117), 'You pervert mage!'),  # Arle: こ～のヘンタイ魔導師が
        (1920, 2030, (95, 117), 'What weird stuff are you thinking?!', 'What weird stuff\nare you thinking?!'),  # Arle: なにヘンなこと考えてんのっ。
        (2120, 2285, (231, 116), "Y-you don't know how terrifying I truly am.", "Y-you don't know how\nterrifying I truly am."),  # opponent: お・・・おまえはオレ様の真の恐ろしさを知らぬようだな。
        (2296, 2340, (95, 117), 'Wh-what?!'),  # Arle: な、なによ！
        (2340, 2488, (231, 116), "Very well. You'll learn the hard way:", "Very well.\nYou'll learn the hard way:"),  # opponent: よかろう。思い知るがいい。
        (2560, 2765, (231, 116), "the Dark Mage's amazing Puyo skills!", "the Dark Mage's\namazing Puyo skills!"),  # opponent: 闇の魔導師の驚異のぷよさばきをなっ！
    ],
    106: [  # SHEZO_T XA6_c2
        (268, 486, (95, 117), "Eek! You're that pervert mage!", "Eek!\nYou're that pervert mage!"),  # Arle: ゲゲッ キミはいつかのヘンタイ魔導師。
        (490, 621, (223, 216), "Wh-who's the pervert here!?"),  # opponent: だ、だーれがヘンタイだー。
        (652, 818, (95, 117), 'You are, you really are.'),  # Arle: キミ、キミ、キミだって。
        (822, 900, (223, 216), 'Huh? Me?'),  # opponent: (えっ オレ？)
        (960, 1026, (223, 216), 'Nooo!'),  # opponent: ちがーーう！
        (1050, 1258, (223, 216), 'I am a pure, upstanding Dark Mage!', 'I am a pure,\nupstanding Dark Mage!'),  # opponent: オレさまは、清く正しい闇の魔導師だ！！
        (1350, 1598, (223, 216), "Now that it's come to this,\nI'll drag you down too..."),  # opponent: こうなればおまえも、ぷよぷよ地獄の暗黒面に
        (1603, 1714, (223, 216), '...to the dark side of the Puyo Underworld!', '...to the dark side\nof the Puyo Underworld!'),  # opponent: 引きずり込んでやる！
        (1716, 1762, (95, 117), '~Red puyo, blue puyo~'),  # Arle: あかぷよ～あおぷよ～♪
        (1762, 1822, (223, 216), 'Crack!'),  # opponent: (ピシッ！)
        (1846, 1906, (95, 117), '~Green puyo, chaaain~'),  # Arle: みどぷよ～連鎖ぁ～♪
    ],
    108: [  # SKELT_N XA4_c2
        (470, 712, (95, 117), 'Quit lounging there and get out of my way!', 'Quit lounging there\nand get out of my way!'),  # Arle: そんなところでくつろいでないでみちをあけてよ。
        (958, 1234, (223, 119), 'Now, now, calm down.\nHave some of this drugged tea.'),  # opponent: まあまあ、おちつけ。この一服もったお茶でも飲んでな。
        (1250, 1436, (95, 117), "Who'd drink tea that dangerous?", "Who'd drink tea\nthat dangerous?"),  # Arle: だ～れが、そんなあぶないお茶を飲むっていうのよ。
        (1450, 1700, (223, 119), "How did you know\nthere's paralysis powder in the tea?!"),  # opponent: どっ、どーしてわかったんだ！？お、お茶の中に、シ、シビレ薬が入ってるって。
        (1708, 1892, (95, 117), 'You just said so yourself!'),  # Arle: さっき自分でゆったくせに！
        (1904, 2266, (223, 119), "Tch, my mistake.\nThen I'll attack the usual way!"),  # opponent: ちっ、オレとしたことが。ならばっいつものように攻めるまでよっ
    ],
    110: [  # SKELT_T XA3_c6
        (521, 828, (223, 119), 'Spring, summer, fall, winter...\ngreen tea is the best!'),  # opponent: はぁ～、春夏秋冬やはり緑茶が一番よなぁ・・・
        (859, 1160, (95, 117), 'Really? If anything, I like black tea better!', 'Really? If anything,\nI like black tea better!'),  # Arle: そーかなぁ ぼくはどっちかってーと紅茶のほうが好きだな！
        (1162, 1398, (223, 119), 'Fool! Drink green tea! Green tea!', 'Fool! Drink green tea!\nGreen tea!'),  # opponent: バカもの～！緑茶を飲め！緑茶を！！
        (1409, 1565, (95, 117), 'Everyone has their own taste!', 'Everyone has\ntheir own taste!'),  # Arle: 人にはそれぞれ好みがあるの！
        (1567, 1822, (223, 119), 'Hmmm, how stubborn!'),  # opponent: んん～～、聞き分けの無い！！
        (1889, 2317, (223, 119), "Then through the Puyo Underworld,\nI'll teach you the wonders of green tea!"),  # opponent: ならば！ぷよぷよ地獄を通じて緑茶の素晴らしさを教えてやろぉーっ！
    ],
    112: [  # SKIYA_N XA9_c2
        (275, 404, (223, 115), 'Wait right there!'),  # opponent: ちょおおっとむわてぇぇぇい！！
        (412, 552, (95, 117), 'Huh? Where? Where are you?'),  # Arle: えーっ？どこ？どこにいるの？
        (582, 701, (223, 115), 'Behold! My ultimate technique!', 'Behold!\nMy ultimate technique!'),  # opponent: 見よ！究極奥義！
        (784, 979, (223, 115), 'Special Wonder Flying 30-Mon Kiiick!', 'Special Wonder\nFlying 30-Mon Kiiick!'),  # opponent: すぺしゃるわんだふりゃあ三十文きぃぃっく
        (981, 1100, (95, 117), 'Waaah!'),  # Arle: うわぁぁあ～
        (1174, 1275, (223, 115), 'Slight miscalculation...'),  # opponent: ちょっと失敗・・・。
    ],
    114: [  # SKIYA_T XA3_c0
        (300, 579, (223, 117), 'Zzz... zzz...'),  # opponent: スー・・・スー・・・。
        (581, 708, (95, 117), "Wh-what's this?"),  # Arle: な、なんだろう？
        (755, 972, (95, 117), "A monster I've never seen before.", "A monster I've\nnever seen before."),  # Arle: 見たことのないモンスターだなぁ。
        (1062, 1216, (95, 117), 'Um... hello?'),  # Arle: あ、あのぉ、もしもし？
        (1240, 1482, (223, 117), "Mmm, you're noisy."),  # opponent: ・・・うーん。うるさいなぁ。
        (1518, 1610, (223, 117), "You're disturbing my nap!"),  # opponent: 昼寝の邪魔だっ！
        (1716, 1879, (95, 117), 'A-a nap?!'),  # Arle: ひ、昼寝！？
        (1904, 2077, (95, 117), 'But why standing on your head?', 'But why standing\non your head?'),  # Arle: でも、どうして逆立ちしながら？
        (2082, 2252, (223, 117), 'How I sleep is my own business!', 'How I sleep\nis my own business!'),  # opponent: どんなカッコで寝ようとボクの勝手だろ！
        (2283, 2546, (223, 117), "I'll beat you so badly\nyou'll never disturb my nap again!"),  # opponent: 二度と昼寝の邪魔が出来ないようコテンパンにしてやる！！
        (2548, 2608, (95, 117), 'Whoa!!'),  # Arle: うわあ！！
    ],
    116: [  # SKYUR_N XA1_c7 (Saturn's hot spring skit; the demolog's PS1 section for this name is the other one)
        (271, 480, (95, 117), "Oh, a girl's taking a hot spring bath.", "Oh, a girl's taking\na hot spring bath."),  # Arle: あ、女の子が温泉に入ってる
        (536, 693, (95, 117), 'I want to get in too~'),  # Arle: 僕も入りたいの
        (716, 776, (223, 117), 'You can come in~'),  # opponent: 入ってもいいよ
        (776, 912, (95, 117), 'Really? Yay!'),  # Arle: ほんと？わーい！
        (1040, 1213, (95, 117), 'Ahh, this feels great.'),  # Arle: いい気分
        (1272, 1448, (223, 117), "You know, I'm your second opponent, Skylla.", "You know, I'm your second\nopponent, Skylla."),  # opponent: あのね、私が二番手のスキュラなんだよ
        (1462, 1640, (95, 117), 'Oh, really? Nice to meet you~'),  # Arle: そうなんだ、よろしく
        (1662, 1846, (223, 117), "Let's soak for a while, then battle.", "Let's soak for a while,\nthen battle."),  # opponent: うん、ゆっくり入ってから勝負しようね
        (1859, 1979, (95, 117), 'Okay.'),  # Arle: うん
        (2525, 2704, (223, 117), "You're still in?"),  # opponent: まだ入ってるの？
        (2770, 2901, (95, 117), "I... I can't take any more..."),  # Arle: 僕もうダメだ
        (2935, 3107, (95, 117), "My head's spinning..."),  # Arle: 頭がクラクラしてきたよ
        (3109, 3262, (223, 117), 'I was waiting for this moment!'),  # opponent: この時を待っていたの
        (3280, 3449, (223, 117), 'Now the battle is mine.'),  # opponent: これで勝負は私のものなの
        (3477, 3657, (223, 117), "...But I'm dizzy from the heat too.", "...But I'm dizzy\nfrom the heat too."),  # opponent: でも私ものぼせたの
    ],
    118: [  # SKYUR_T XA6_c7 (Saturn's dog skit)
        (268, 373, (223, 116), 'Woof, woof, woof!'),  # opponent: わんわん、わん。
        (384, 466, (95, 117), 'Oh! So cute!'),  # Arle: あ、かわいい！
        (551, 738, (95, 117), 'There, there. Good doggy, good doggy.', 'There, there.\nGood doggy, good doggy.'),  # Arle: よしよしいいコいいコ。
        (772, 909, (223, 116), "Heh heh~ I'll take this~!"),  # opponent: へへーん。もらってくよぉ。
        (909, 1034, (95, 117), 'Waah, my Puyo bun!'),  # Arle: あーー！ぼくのぷよまん！
        (1069, 1207, (223, 116), 'Munch, munch... gulp!'),  # opponent: パクパク。ごっくん。
        (1231, 1447, (95, 117), "Unforgivable! If you're that hungry,", "Unforgivable!\nIf you're that hungry,"),  # Arle: 許せないっ！そんなにお腹が減ってるなら、
        (1467, 1636, (95, 117), 'then eat this Puyo Puyo too!'),  # Arle: このぷよぷよも食べさせてあげるよ！
        (1684, 1744, (95, 117), 'Ah...'),  # Arle: あ・・・
        (1712, 1772, (223, 116), 'Hm?'),  # opponent: ん？
    ],
    120: [  # SUKE_N XA5_c1
        (268, 536, (223, 113), '~Fiiish, fi-fi-fi-fi, fishy-fiiish, gyo!~'),  # opponent: ふぃっしゅ～、ふぃふぃふぃふぃ、ふぃっしゅふぃ～っしゅ、ぎょっ♪
        (559, 861, (95, 117), 'Hmm... Not beautiful, no matter when I see him.', 'Hmm... Not beautiful,\nno matter when I see him.'),  # Arle: う～ん。いつ見ても美しくないなぁ。
        (900, 1254, (223, 113), "What?! What about these legs\nisn't beautiful?!"),  # opponent: なんだと、うお？この脚の、ど～こが美しくないとっ。うおっ？
        (1256, 1674, (95, 117), "Oh, no, it's not the legs so much... I mean,\nin your case..."),  # Arle: あっ、いや、脚がどうのっていうより、その、つまりキミの場合は・・。
        (1676, 1736, (223, 113), 'Gyo! Gyo! Gyo-gyo-gyo-gyooh!'),  # opponent: ぎょっぎょっ！ぎょぎょぎょぎょぎょぎょお！
        (1738, 1950, (223, 113), 'Anyone who knocks my gorgeous legs...', 'Anyone who knocks\nmy gorgeous legs...'),  # opponent: この自慢の脚線美にケチをつけるヤツは
        (2005, 2143, (223, 113), '...gets punished with Puyo Puyo!', '...gets punished\nwith Puyo Puyo!'),  # opponent: ぷよぷよでおしおきだ～っ。
    ],
    122: [  # SUKE_T XA2_c3
        (268, 449, (223, 114), 'Fish fish fish fish fish fish fish fish fish!', 'Fish fish fish fish fish\nfish fish fish fish!'),  # opponent: ふぃっしゅふぃっしゅ…ふぃっしゅ！
        (468, 528, (223, 114), 'Fiiish!'),  # opponent: ふぃーーっしゅっ！
        (549, 919, (95, 117), 'Whoa! Your dancing is even wilder\nand more passionate than before!'),  # Arle: おおっ！以前にもまして おどりが激しく、そして情熱的に。
        (1009, 1081, (223, 114), 'Heh heh heh, so there!'),  # opponent: ふっふふーのふーんだ！
        (1128, 1240, (223, 114), 'Ever since I lost to you last time,', 'Ever since I lost\nto you last time,'),  # opponent: 前回おまえに負けてからなぁ、
        (1284, 1601, (223, 114), "I've trained at dancing\nuntil I sweated blood!"),  # opponent: 俺は血のにじむようなダンスの特訓をし・た・の・だぁー！
        (1607, 1760, (223, 114), 'Fish fish fish fish...'),  # opponent: (moonwalk, PS1 voice only)
        (1960, 2170, (95, 117), 'So, did you get better at Puyo Puyo?', 'So, did you get\nbetter at Puyo Puyo?'),  # Arle: で、ぷよぷよの方はうまくなったの？
        (2296, 2432, (223, 114), 'Wh-wh-what?'),  # opponent: ・・・な、な、なにが？
        (2440, 2619, (95, 117), 'I said, did you get better at Puyo Puyo?', 'I said, did you get\nbetter at Puyo Puyo?'),  # Arle: だから、ぷよぷよはうまくなったの？
        (2669, 2729, (223, 114), 'What?'),  # opponent: なにが？
        (2800, 2922, (95, 117), 'Hey, come ooon~!'),  # Arle: ヘイ、カモ～ン
    ],
    124: [  # TRIO_N XAA_c2
        (266, 402, (223, 113), 'Kii. Kaa. Pii.'),  # opponent: きい。かあ。ぴい。
        (404, 652, (95, 117), 'Hey, no fair! Is three against one allowed?', 'Hey, no fair! Is three\nagainst one allowed?'),  # Arle: あっ、ずっる～い ３対１なんてありなの？
        (674, 790, (223, 113), 'Kyaaah! Umyaaah! Kubyaaah!'),  # opponent: きゃあああ！うみゃあああ！くびゃあああ！
        (792, 1040, (95, 117), "O-okay, okay. It's allowed."),  # Arle: わっわかりました ありでいいです。
    ],
    126: [  # TRIO_T XA2_c2
        (278, 474, (223, 113), 'Kii-kii, kaa-kaa, pii-pii...'),  # opponent: きぃきぃ、かぁかぁぴぃぴぃ・・・
        (476, 770, (95, 117), 'Hey, what are you three talking about?', 'Hey, what are you three\ntalking about?'),  # Arle: ねえ、３人そろってなんの話してるの？
        (788, 871, (223, 113), 'Kii-kii, kaa-kaa, pii-pii...'),  # opponent: きぃきぃ、かぁかぁぴぃぴぃ・・・
        (873, 990, (95, 117), "Hey! Don't ignore me!"),  # Arle: ちょっと！無視しないでよぉ～！
        (1145, 1395, (223, 113), 'Kii-kii, kaa-kaa, pii-pii...'),  # opponent: きぃきぃ、かぁかぁぴぃぴぃ・・・
        (1399, 1558, (95, 117), 'Say something, will you?!'),  # Arle: なんとか言ったらどうなの！！
        (2005, 2207, (223, 113), 'Ahahahaha! Kyahahahaha!'),  # opponent: あはははははは！きゃーははははは！
        (2274, 2430, (95, 117), 'Whoa! Are you making fun of me?!', 'Whoa! Are you\nmaking fun of me?!'),  # Arle: うわぁ！バカにしてんの！？
        (2432, 2573, (95, 117), "That's it, let's battle!!"),  # Arle: こうなったら勝負だ！！
        (2575, 3098, (223, 113), 'Kyahahaha...'),  # opponent: キャアハハハ・・・
    ],
    128: [  # UROKO_N XA9_c3
        (271, 452, (192, 56), "You... you came to bully me, didn't you?", "You... you came to bully me,\ndidn't you?"),  # opponent: あなた・・・・わたしをいじめにきたのね。
        (468, 587, (95, 117), 'Huh? N-no, nothing like that...', 'Huh?\nN-no, nothing like that...'),  # Arle: えっ？いえ、そんなことは・・・
        (590, 751, (192, 56), 'Yes, that must be it!', 'Yes,\nthat must be it!'),  # opponent: そうよ。そうにきまってるわ。
        (752, 812, (95, 117), 'U-um...'),  # Arle: あ、あの・・・。
        (783, 1003, (192, 56), "How cruel! I haven't done anything!", "How cruel! I haven't\ndone anything!"),  # opponent: ひどいわ。わたし何もしていないのに。
        (1041, 1327, (95, 117), "Whoa... I didn't know she was this type...", "Whoa... I didn't know\nshe was this type..."),  # Arle: うわあ・・・、このコってこの手のタイプだったとは・・・。
    ],
    130: [  # UROKO_T XA8_c0
        (296, 481, (223, 127), "You... you came to bully me, didn't you?", "You... you came to bully me,\ndidn't you?"),  # opponent: ・・・あなた、わたしをイジメにきたのね。
        (513, 605, (95, 117), "Huh? No, no..."),  # Arle: えっ？ちがうちがう・・・
        (607, 785, (223, 127), 'Yes! Yes! That must be it!'),  # opponent: そうよ！そうよっ！そうに決まってるわ。
        (787, 901, (95, 117), 'Now, now, calm down.'),  # Arle: まあまあ、落ち着いて。
        (905, 1045, (223, 127), "Stay back! Come closer and I'll cry!", "Stay back!\nCome closer and I'll cry!"),  # opponent: こないでっ！きたら、泣くわよ。
        (1067, 1258, (95, 117), 'Ugh... Then what am I supposed to do?', 'Ugh... Then what am\nI supposed to do?'),  # Arle: あ～もう・・・。じゃあ、どうしろってーの？
        (1271, 1397, (223, 127), 'Battle me in the Puyo Underworld.', 'Battle me in the\nPuyo Underworld.'),  # opponent: ぷよぷよ地獄で勝負して。
        (1425, 1535, (95, 117), 'Wh-why?!'),  # Arle: な、なにゆえ？
    ],
    132: [  # WILLO_N XAA_c3
        (285, 412, (231, 93), 'Booo...'),  # opponent: ぼ～～～
        (428, 547, (95, 117), 'You look awfully relaxed.'),  # Arle: ずいぶん気持ちよさそうだね。
        (596, 706, (231, 93), 'Booo...'),  # opponent: ぼ～～～
        (715, 817, (95, 117), 'Heh. But what a funny face.'),  # Arle: ふふっ。でも、おかしな顔。
        (821, 959, (95, 117), "Like you're not thinking about anything.", "Like you're not thinking\nabout anything."),  # Arle: な～んにも考えてないって感じ。
        (968, 1028, (231, 93), 'BOOO!!'),  # opponent: ぼうぅ！！
        (991, 1065, (95, 117), 'Whoa! It got mad!'),  # Arle: うわっ！おこった！
    ],
    134: [  # WILLO_T XA7_c5
        (296, 360, (223, 46), 'Booo!'),  # opponent: ぼぉっ！！
        (338, 458, (63, 117), 'Wh-whoa! So bright!'),  # Arle: わ、わっ！ま、まぶしい！
        (518, 578, (223, 46), 'Boboo!'),  # opponent: ぼぼう！
        (609, 765, (63, 117), "I won't lose at being bright!"),  # Arle: まぶしいのだったら負けないぞ！
        (788, 861, (63, 117), 'Hah! Light!'),  # Arle: えいっ！ライトッ！！
        (933, 1063, (223, 46), 'Mygaaah...'),  # opponent: まいがぁぁぁ。
        (1265, 1382, (63, 117), 'Phew, I win that round!'),  # Arle: うーん。今のは、ぼくの勝ちだね。
        (1421, 1608, (63, 117), 'But the real battle starts now!', 'But the real\nbattle starts now!'),  # Arle: でも、ホントの勝負はこれからだよ！
    ],
    136: [  # WITCH_N XA8_c3
        (268, 353, (231, 114), 'Ohohohoho!'),  # opponent: ほ～ほほほほ。
        (398, 633, (231, 114), 'First, I commend you\nfor making it this far.'),  # opponent: まずはここにたどりつけたこと、ほめてさしあげますわ。
        (643, 719, (95, 117), 'Grrr...'),  # Arle: う～～～～。
        (724, 920, (95, 117), 'Why does everyone keep getting in my way?', 'Why does everyone\nkeep getting in my way?'),  # Arle: なんでみんなぼくのジャマばっかりするの。
        (949, 1196, (231, 114), 'How brazen, still saying such things!', 'How brazen,\nstill saying such things!'),  # opponent: まあ、しらじらしい。まだそんなことをおっしゃるなんて。
        (1244, 1428, (231, 114), 'Reflect on yourself a little\nin the Nuisance Puyo Underworld!'),  # opponent: おじゃまぷよ地獄で少しは反省なさい。
        (1454, 1514, (231, 114), 'Ohohoho!!'),  # opponent: おほほほ！！
    ],
    138: [  # WITCH_T XA6_c3
        (298, 517, (200, 114), "Isn't the view from here lovely?", "Isn't the view\nfrom here lovely?"),  # opponent: ここからのながめって、ステキだと思いません？
        (541, 604, (95, 117), 'Let me see...'),  # Arle: どれどれ。
        (643, 703, (200, 114), 'Heave-ho!'),  # opponent: そーれ！
        (678, 832, (95, 117), 'Whoa! What are you doing?!'),  # Arle: わあっ！なんてことすんのっ！
        (841, 993, (95, 117), 'I almost fell!'),  # Arle: ぼくもう少しで落ちるとこだったじゃないかあ！
        (997, 1215, (200, 114), 'Ohohoho! Good reflexes.'),  # opponent: ほーほほほ。なかなかの反射神経ですわ。
        (1250, 1497, (200, 114), "I suppose you're worthy of fighting me.", "I suppose you're\nworthy of fighting me."),  # opponent: このわたしと戦う資格があるっていうことかしら。
        (1508, 1570, (200, 114), 'Ohohoho.'),  # opponent: おほほほ。
        (1574, 1761, (95, 117), 'Hmph... Saying whatever you like!', 'Hmph...\nSaying whatever you like!'),  # Arle: む～…。何よ かってなこと いってくれちゃって！
        (1781, 1891, (95, 117), "Now I'm mad!"),  # Arle: もう頭にきたぞ。
    ],
    140: [  # ZOMBI_N XA9_c1
        (270, 380, (223, 113), 'My... my clothes...'),  # opponent: ふっ 服がぁぁぁっ。
        (395, 460, (95, 117), 'Wh-what is it?'),  # Arle: なっなんなの？
        (479, 571, (223, 113), "They're in tatters..."),  # opponent: ボロボロだぁぁっ。
        (663, 964, (95, 117), "In your case, it's not just your clothes\nthat are in tatters."),  # Arle: キミの場合、ボロボロなのは服だけじゃないでしょ。
        (1006, 1413, (223, 113), "So if I win, I'm taking your clothes!", "So if I win,\nI'm taking your clothes!"),  # opponent: てなわけで、オレが勝ったらその服をもらうぞぉぉ。
    ],
    142: [  # ZOMBI_T XA5_c6
        (290, 404, (223, 118), "I can't find it..."),  # opponent: 見つからな～い！
        (426, 563, (95, 114), 'Huh? What are you looking for?'),  # Arle: あれ？何さがしてんの？
        (619, 822, (223, 118), 'I dropped my guts somewhere...', 'I dropped\nmy guts somewhere...'),  # opponent: 腸をどこかに落としてしまったあああ。
        (824, 1051, (95, 114), 'Your guts?! Who drops those?'),  # Arle: ハラワタ！？落とすかな、ふつう・・・。
        (1085, 1300, (223, 118), "Ohh, what's under your feet is...", "Ohh, what's under\nyour feet is..."),  # opponent: おおー？おまえの足の下にあるのはあああ。
        (1302, 1462, (95, 114), 'Whoa! Th-this is definitely...'),  # Arle: わあっ！こ、これはまさしく！
        (1496, 1783, (223, 118), "Stepping on my guts?\nI'll never forgive you!"),  # opponent: オレの腸をふむなんて、絶対にゆるさあああんっ！
        (1785, 1962, (95, 114), "Whoa, sorry, sorry! But you're stepping\non them too, you know?"),  # Arle: うわぁ、ゴメンゴメン。でも自分もふんでるよぉ？
    ],
    144: [  # ZOU_N XA7_c1
        (277, 598, (223, 116), "Climbing all the way up here?\nYou're really something, zoh!"),  # opponent: ここまで登ってくるとは、大したヤツだぞう
        (639, 802, (95, 117), 'Whoa, whoa, hey!'),  # Arle: わっわわっちょっと。
        (862, 1116, (223, 116), "How's that? My earthquake stomp!", "How's that?\nMy earthquake stomp!"),  # opponent: どうだ？オレ様の震脚は
        (1118, 1448, (95, 117), 'Whoa! P-pretty impressive.'),  # Arle: わあああああ！なっなかなかだと思うよ。
        (1495, 1651, (95, 117), "That's enough. Let's battle already!", "That's enough.\nLet's battle already!"),  # Arle: もういいよ。はやく勝負を。
    ],
    146: [  # ZOU_T XA1_c6
        (268, 465, (223, 116), 'Pao-pao-pao... pao-pao-pao...'),  # opponent: パオパオパオ・・・パオパオパオ・・・
        (467, 527, (223, 116), 'Pao?'),  # opponent: パオ？
        (546, 640, (223, 116), 'Pao-pao?'),  # opponent: パオパオ？
        (888, 1181, (223, 116), 'Coming to wreck my place of peace again?', 'Coming to wreck my\nplace of peace again?'),  # opponent: またオレさまのやすらぎの場を荒らしに来るなんて！
        (1236, 1446, (223, 116), 'Unforgivable, zoh!'),  # opponent: ゆるさない、ぞぉ～！
        (1516, 1722, (95, 117), "Whaaat? What's that supposed to mean?", "Whaaat? What's that\nsupposed to mean?"),  # Arle: なぁにそれ？どーいう意味！？
        (1749, 1942, (95, 117), "You make it sound like I'm the bad guy!", "You make it sound\nlike I'm the bad guy!"),  # Arle: まるでぼくが悪者みたいな言い方じゃないか！
        (1990, 2343, (223, 116), 'Not "like"... you ARE, zoh!'),  # opponent: みたいじゃなくて、そうなんだ、ぞぉ～！
        (2370, 2559, (95, 117), 'Ah, how mean!'),  # Arle: あ～、ひっどいなあ
        (2637, 3018, (223, 116), "You can't talk your way out of it, zoh!", "You can't talk\nyour way out of it, zoh!"),  # opponent: いい逃れは、でぇきぃなぁいぞぉ～～！！
        (3291, 3660, (95, 117), "Then let's settle who's right\nin the Puyo Underworld!"),  # Arle: じゃあ、ぷよぷよ地獄で白黒ハッキリさせようじゃないの！
    ],
    148: [  # ED_EASY XA1_c2
        (270, 505, (160, 218), 'I... I won...!'),  # Arle: か…勝った！
        (666, 760, (160, 218), 'Nnngh...'),  # Arle: んーー、
        (823, 1013, (160, 218), 'I did it! I did it! I did iiit!'),  # Arle: やった！やった！やったぁー！
        (1065, 1351, (160, 218), "Now I'm the Puyo Puyo Master!"),  # Arle: これでぼくがぷよぷよマスターだ！
        (1468, 1557, (160, 190), 'Heh heh...'),  # opponent: フフフ…。
        (1649, 1709, (160, 190), "Don't make me laugh."),  # opponent: 笑わせてくれるわ。
        (1790, 2134, (160, 190), "I'll show you who\nthe real Puyo Master is!"),  # opponent: 本物のぷよマスターが誰なのか、私が教えてやろう。
        (2175, 2367, (160, 190), 'Heh heh heh heh...'),  # opponent: フフフフフ…。
        (2383, 2624, (160, 190), 'Ha ha ha ha ha...'),  # opponent: フハハハハハ…。
        (2658, 2760, (160, 190), 'Ha ha ha ha...'),  # opponent: ハッハッハッハッ……
        (2785, 2938, (160, 190), 'Ha... ha-CHOO!'),  # opponent: ハックショーイ！
    ],
    150: [  # ED_NORM XA1_c3; from R + 0 the post-credit scene (XA2_c7, Satan off screen)
        (268, 486, (160, 218), "All right! I'm the winner!"),  # Arle: やったー。ぼくの勝ちだ。
        (521, 680, (160, 190), 'D-darn it!'),  # opponent: くっくっそー。
        (684, 800, (160, 218), 'Huh? Huh? What?'),  # Arle: え？え？あら？
        (878, 958, (160, 218), 'W-wait a minute!'),  # Arle: ちょっ、ちょっとまってよ
        (960, 1092, (160, 218), 'The ground is moving!'),  # Arle: 地面が動いているよ
        (1103, 1219, (160, 190), 'I-I-I have no idea!'),  # opponent: わ、私は、し、知らんぞ・・・
        (1225, 1310, (160, 218), 'No idea?!'),  # Arle: 知らんぞってそんな。
        (1350, 1483, (160, 218), "Wh-what's going on?!"),  # Arle: ど、どうなってるのー！
        (2004, 2081, (160, 218), "I-I'm saved..."),  # Arle: た、助かった・・・。
        (2130, 2215, (160, 218), 'Hm?'),  # Arle: ん？
        (2219, 2470, (160, 190), "I caaan't flyyy!"),  # opponent: 飛ーべーまーしぇーーーん！
        (2703, 3061, (160, 218), 'Zzz... (yawn) zzz...'),  # Carbuncle: ぐー・・・（あくび）ぐー（寝息）
        (R + 510, R + 700, (160, 190), 'Ah... ahh... ah...'),  # opponent: あ・・・ああ・・・あ・・・。
        (R + 728, R + 920, (160, 190), 'Ah, ahh, ah...'),  # opponent: あ、ああ、あ・・・・・・。
        (R + 1110, R + 1270, (160, 190), 'Mmm... mmmm...'),  # opponent: うーん・・・ううーん・・・。
        (R + 1272, R + 1440, (160, 190), 'Honeymoon... mmm... mmm...'),  # opponent: ハネムーン・・・・・・。うーん・・・うーん・・・。
    ],
    152: [  # ED_MASK XA1_c4
        (441, 547, (160, 218), 'Whaaat? No way!'),  # Arle: え～うそ～！
        (556, 772, (160, 218), "Masked Satan is the super-handsome,\nlong-legged Satan..."),  # Arle: マスク・ド・サタンがあのチョー美形で足の長～い
        (774, 1041, (160, 218), "...who I secretly admire?!\nThey're the same person?!"),  # Arle: 実はぼくが憧れてたりするサタン様と同じ人だったなんてっ
        (1160, 1240, (160, 190), "...Or so I'd like to hear."),  # opponent: な～んてな。
        (1295, 1473, (160, 218), 'I knew it was Satan all this time...'),  # Arle: なーんだやっぱりサタンじゃん
        (1552, 1696, (160, 218), "Carby, let's go home."),  # Arle: カーくんお家帰ろーか
        (1700, 1800, (160, 190), 'W-wait!'),  # opponent: ま、まってくれ・・・・
        (1871, 2130, (160, 190), 'How... why did you know I was Satan?'),  # opponent: どうして、なぜ、私がサタンだとわかったのだ
        (2195, 2382, (160, 218), 'I already told you that before the battle.'),  # Arle: ぼくは戦う前から言ってたじゃないか
        (2413, 2526, (160, 190), 'N-no!'),  # opponent: そっそんな～
        (2530, 2683, (160, 218), "I'm starting to get tired now. Bye-bye!"),  # Arle: ぼく、もうつかれたよ バイバイ
        (2747, 2921, (160, 190), "Don't just leave me behind!"),  # opponent: おいてかないで～
        (3072, 3336, (160, 190), "Carby, you won't leave me, right?"),  # opponent: カーくんはいかないよな・・・
        (3638, 3790, (160, 190), 'Carby!'),  # opponent: カーーく～～ん！
    ],
    154: [  # ED_TUU XA1_c0
        (268, 572, (160, 218), "All right! I'm number one!"),  # Arle: やったー！ぼくがいっちばーん！
        (668, 965, (160, 218), 'Our long battle is finally over!'),  # Arle: はぁー、やっと長かった戦いが終わる！
        (1100, 1460, (160, 218), 'Nobody can beat me now!'),  # Arle: もう誰も僕に勝てる人はいない！
        (1510, 1680, (160, 218), "But still, it's so cool..."),  # Arle: でもすごいなぁ
        (1700, 1940, (160, 218), "There's so much in this world I don't know."),  # Arle: この世界には僕の知らないことがいっぱいある
        (1980, 2285, (160, 218), 'I bet there are lots more\nstrange people out there.'),  # Arle: きっと、まだ変わった人たちがいっぱいいるに違いないよ
        (2474, 2579, (160, 218), 'Ah! Carby!'),  # Arle: ああ、カーくん！
        (2680, 2740, (160, 190), 'Guu!'),  # opponent: グー！
        (2742, 2914, (160, 218), 'Carby, are you hungry?'),  # Arle: えっ、カーくんお腹減ったの？
        (2952, 3168, (160, 218), "Me too. Let's go home and eat something."),  # Arle: そうだね、お家に帰って何か食べよ
        (3180, 3290, (160, 190), 'Guguguu!'),  # opponent: グッグッグー
        (3292, 3566, (160, 218), "Carby, you'll make me curry? Yay!"),  # Arle: カーくんがカレー作ってくれるの？やったー！
        (3573, 3633, (160, 190), 'Guu!'),  # opponent: グー！
        (3635, 3784, (160, 218), 'But do we have pickled onions?'),  # Arle: ふぅ、でも、ラッキョあったっけ？
        (3893, 4127, (160, 218), 'Carby, do you like pickled onions\nbetter than relish?'),  # Arle: カーくんは、福神漬けよりやっぱラッキョの方が好き？
        (4133, 4193, (160, 30), 'Guu!'),  # opponent: (うん) (top: the staff roll starts)
        (4296, 4470, (160, 30), 'By the way, Carby,\nwhere have you been all this time?'),  # Arle: ところで、カーくん、今までどこにいたの？
    ],
}
