"""Persistent fraud choice contract. Never renumber existing stored IDs."""

FRAUD_OPTIONS = {'q1': ('돈을 빌려주는 거래', '물품 거래', '투자·수익 약속', '서비스·계약 거래', '기타'),
 'q2': ('가족·친척', '친구·지인', '온라인에서 알게 된 사람', '거래를 통해 만난 사람', '모르는 사람'),
 'q3': ('돈을 건넸습니다', '물건을 건넸습니다', '둘 다 건넸습니다', '건네지 않았습니다', '잘 모르겠습니다'),
 'q4': ('100만 원 미만', '100만~500만 원 미만', '500만~1,000만 원 미만', '1,000만 원 이상', '모르겠습니다'),
 'q5': ('최근 1개월 내', '1~6개월 전', '6개월~1년 전', '1년 이상 전', '기억나지 않음'),
 'q6': ('정해진 날짜에 갚겠다고 했습니다',
        '물건·서비스를 제공하겠다고 했습니다',
        '수익을 보장한다고 했습니다',
        '기타 약속',
        '구체적인 약속이 없었습니다'),
 'q7': ('송금 내역', '메시지·채팅 기록', '차용증·계약서', '통화 녹음', '목격자·기타', '없음·모름', '자료 없음', '보유 여부 모름'),
 'q8': ('전혀 이행되지 않음', '일부만 이행됨', '전부 이행됨', '아직 이행 기한 전', '모르겠습니다')}
FRAUD_UNKNOWN_CHOICES = {"q3": "5", "q4": "5", "q5": "5", "attempt_when": "5", "q8": "5"}
FRAUD_MATERIAL_STATES = {"6": "legacy_none_or_unknown", "7": "none", "8": "unknown"}
FRAUD_LEGACY_MATERIAL = "6"


def check_fraud_choices(key, options):
    """Reject accidental reordering/removal before it can reinterpret saved values."""
    expected = FRAUD_OPTIONS.get(key)
    if expected is not None and options != expected:
        raise ValueError(f"{key}: 기존 선택지 번호와 의미를 보존해야 합니다.")
