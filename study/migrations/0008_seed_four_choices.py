"""Install four-choice exercises alongside their original source material.

Topic structure: https://www.lpi.org/ja/exam-101-102-objectives/
and https://www.lpi.org/ja/exam-201-202-objectives/.
"""

import json
import re
from pathlib import Path

from django.db import migrations


TOPICS = {
    "101": {
        "101": "システムアーキテクチャ",
        "102": "Linuxのインストールとパッケージ管理",
        "103": "GNUとUnixコマンド",
        "104": "デバイス、Linuxファイルシステム、ファイルシステム階層標準",
    },
    "102": {
        "105": "シェルとシェルスクリプト",
        "106": "ユーザーインターフェースとデスクトップ",
        "107": "管理業務",
        "108": "主要なシステムサービス",
        "109": "ネットワークの基礎",
        "110": "セキュリティ",
    },
    "201": {
        "200": "キャパシティプランニング",
        "201": "Linuxカーネル",
        "202": "システムの起動",
        "203": "ファイルシステムとデバイス",
        "204": "ストレージの高度な管理",
        "205": "ネットワーク構成",
        "206": "システム保守",
    },
    "202": {
        "207": "DNSサーバー",
        "208": "Webサービス",
        "209": "ファイル共有",
        "210": "ネットワーククライアントの管理",
        "211": "メールサービス",
        "212": "システムセキュリティ",
    },
}


def populate(apps, schema_editor):
    db = schema_editor.connection.alias
    exams = apps.get_model("study", "Exam").objects.using(db)
    topics = apps.get_model("study", "Topic").objects.using(db)
    questions = apps.get_model("study", "Question").objects.using(db)
    sources = apps.get_model("study", "QuestionSource").objects.using(db)
    fields = ["topic", "quiz_prompt", "option_a", "option_b", "option_c", "option_d", "correct_option", "quiz_feedback"]
    for exam_code, names in TOPICS.items():
        exam = exams.get(code=exam_code)
        topic_ids = {code: topics.get_or_create(exam=exam, code=code, defaults={"name": name})[0].pk
                     for code, name in names.items()}
        path = Path(__file__).with_name("quiz_bank_v1") / f"{exam_code}.json"
        records = {row["key"]: row for row in json.loads(path.read_text(encoding="utf-8"))}
        changed = []
        for question in questions.filter(exam=exam, correct_option="").only("pk", "prompt", "source_key"):
            key = question.source_key
            if not key:
                label = re.match(r"^【\d+\.\d+-\d+】", question.prompt)
                key = label.group() if label else None
            if key not in records:
                continue
            row = records[key]
            question.topic_id = topic_ids[row["topic"]]
            question.quiz_prompt = row["stem"]
            question.option_a, question.option_b, question.option_c, question.option_d = row["options"]
            question.correct_option = row["correct"]
            question.quiz_feedback = row["feedback"]
            changed.append(question)
        questions.bulk_update(changed, fields, batch_size=100)
    sources.filter(slug="lpi").update(usage_note=(
        "四択はLPIC Labが作成した確認問題です。関連する公式教材の演習と解答を日本語原文で抜粋しています。個人の非営利学習向け。"
    ))
    sources.filter(slug="journey").update(usage_note=(
        "LPIC Lab が試験・分野別に分類し、選択肢を1つ追加して四択に編集しました。掲載版にも同じライセンスを適用します。"
    ))


class Migration(migrations.Migration):
    dependencies = [("study", "0007_topics_and_four_choices")]
    operations = [migrations.RunPython(populate, migrations.RunPython.noop)]
