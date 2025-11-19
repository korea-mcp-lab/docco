from urllib.parse import urlparse


def extract_github_repo_path(input_str: str) -> str:
  """
  GitHub URL 또는 'owner/repo' 문자열에서 'owner/repo' 부분만 추출합니다.
  예:
  - "https://github.com/SoTaeHo/JavaAlgorhitm" -> "SoTaeHo/JavaAlgorhitm"
  - "SoTaeHo/JavaAlgorhitm" -> "SoTaeHo/JavaAlgorhitm"
  """
  if not input_str:
    return None

  input_str = input_str.strip()

  # URL 형태인 경우
  if input_str.startswith("http"):
    parsed = urlparse(input_str)
    # path는 '/SoTaeHo/JavaAlgorhitm' 형태이므로 앞의 '/' 제거
    path = parsed.path.strip("/")
    # 혹시 뒤에 .git이 붙어있다면 제거
    if path.endswith(".git"):
      path = path[:-4]
    return path

  # 이미 owner/repo 형태인 경우 그대로 반환
  return input_str