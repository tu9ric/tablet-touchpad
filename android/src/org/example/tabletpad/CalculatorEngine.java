package org.example.tabletpad;
/** Small bounded arithmetic parser, independent of Android and script engines. */
public final class CalculatorEngine{
 private final String s;private int at;private CalculatorEngine(String value){if(value.length()>160)throw new IllegalArgumentException("Слишком длинно");s=value.replace('×','*').replace('÷','/').replace(',','.');}
 public static String calculate(String value){CalculatorEngine p=new CalculatorEngine(value);double n=p.sum();p.space();if(p.at!=p.s.length()||!Double.isFinite(n))throw new IllegalArgumentException("Проверьте выражение");return java.math.BigDecimal.valueOf(n).setScale(8,java.math.RoundingMode.HALF_UP).stripTrailingZeros().toPlainString();}
 private void space(){while(at<s.length()&&s.charAt(at)==' ')at++;}private boolean take(char c){space();if(at<s.length()&&s.charAt(at)==c){at++;return true;}return false;}
 private double sum(){double n=product();while(true){if(take('+'))n+=product();else if(take('-'))n-=product();else return n;}}
 private double product(){double n=value();while(true){if(take('*'))n*=value();else if(take('/')){double v=value();if(v==0)throw new IllegalArgumentException("Деление на ноль");n/=v;}else return n;}}
 private double value(){if(take('+'))return value();if(take('-'))return -value();if(take('(')){double n=sum();if(!take(')'))throw new IllegalArgumentException("Закройте скобку");return n;}space();int start=at;while(at<s.length()&&(Character.isDigit(s.charAt(at))||s.charAt(at)=='.'))at++;if(start==at)throw new IllegalArgumentException("Введите число");return Double.parseDouble(s.substring(start,at));}
}
