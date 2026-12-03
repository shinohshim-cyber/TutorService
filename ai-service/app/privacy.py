"""Conservative exclusion shared by extraction and isolated document preprocessing."""
import re
PRIVATE=re.compile(r'주민|비밀번호|password|token|메일|주소|전화|카톡|연락처|건강|치료|질병|복용|성격|병력|진단|우울|adhd|자해|성생활|종교|정치|성적.?지향|생년|생일|https?://|@|\d{3}[- ]?\d{3,4}[- ]?\d{4}|\d{6}[- ]?[1-4]\d{6}',re.I)
