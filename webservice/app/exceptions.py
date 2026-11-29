"""사용자에게 보여줄 파이프라인 오류."""


class RecognitionError(Exception):
    """팀원 함수에서 사용자가 읽을 수 있는 오류 메시지를 담아 올릴 때 사용.

    이 오류는 pipeline.py에서 잡아서 job.error에 메시지 그대로 저장된다.
    다른 Exception은 "ExceptionType: message" 형식으로 저장되어 개발자용으로만 쓰인다.

    사용 예시 (team/ocr.py 안에서):
        raise RecognitionError("치수 숫자를 찾지 못했어요. 숫자를 더 크고 진하게 적어서 다시 찍어 주세요.")
    """
    pass
