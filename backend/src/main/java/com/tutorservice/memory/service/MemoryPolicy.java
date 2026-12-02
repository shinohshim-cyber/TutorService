package com.tutorservice.memory.service;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.service.MemberService;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.Pattern;
public final class MemoryPolicy {
    private MemoryPolicy() {}
    public static final Set<String> TYPES=Set.of("GOAL","PREFERENCE","WEAKNESS","PROGRESS");
    private static final Pattern PRIVATE=Pattern.compile("(?i)(주민|비밀번호|password|token|메일|이메일|주소|전화|카톡|연락처|건강|치료|질병|복용|성격|병력|진단|우울|adhd|자해|성생활|종교|정치|성적.?지향|생년|생일|https?://|[\\w.+-]+@[\\w.-]+|\\d{3}[- ]?\\d{3,4}[- ]?\\d{4}|\\d{6}[- ]?[1-4]\\d{6})");
    public static boolean safe(String value) {return value!=null&&!value.contains("@")&&!PRIVATE.matcher(value).find()&&value.chars().noneMatch(c->c<32&&c!='\n'&&c!='\t'||c==127);}
    public static String value(String type,String value) {
        if(!TYPES.contains(type)||value==null||!safe(value)||value.isBlank()||value.strip().getBytes(StandardCharsets.UTF_8).length>360) throw ApiException.invalid();
        return value.strip();
    }
    public static boolean explicit(String type,String value) {return switch(type){
        case "GOAL"->value.contains("목표");
        case "PREFERENCE"->value.contains("선호");
        case "WEAKNESS"->(value.contains("어렵")||value.contains("어려")||value.contains("모르"))&&topic(value);
        case "PROGRESS"->(value.contains("완료")||value.contains("마쳤")||value.contains("끝냈"))&&topic(value);
        default->false;};}
    private static boolean topic(String v){return List.of("분수","통분","약분","함수","그래프","방정식","확률","학습","연습","복습","단원").stream().anyMatch(v::contains);}
    public static String fingerprint(String type,String value){return MemberService.sha256(type+":"+Normalizer.normalize(value,Normalizer.Form.NFC).strip().replaceAll("\\s+"," ").toLowerCase(Locale.ROOT));}
    public static int days(String type){return switch(type){case "PREFERENCE"->365;case "WEAKNESS"->90;default->180;};}
    public static double confidence(String type){return Set.of("GOAL","PREFERENCE").contains(type)?1.0:0.8;}
    public static String slot(String type,String value){
        if(type.equals("GOAL"))return "learning";if(type.equals("PREFERENCE"))return "style";
        return List.of("약분","통분","그래프","방정식","확률","함수","분수").stream().filter(value::contains).findFirst().orElse("learning");
    }
    public static double decay(double salience,double ageDays){return salience*Math.exp(-0.01*Math.max(0,ageDays));}
}
