import org.objectweb.asm.*;
import java.io.*;
import java.util.*;
import java.util.zip.*;
class Frames {
public static void main(String[] args)throws Exception{
 int n=0;
 try(ZipFile z=new ZipFile("app.jar");ZipOutputStream o=new ZipOutputStream(new FileOutputStream("framed.jar"))){
 for(ZipEntry e:Collections.list(z.entries())){
 if(!e.getName().endsWith(".class")||!e.getName().startsWith("id/rusaai/")&&!e.getName().startsWith("com/google/mediapipe/")&&!e.getName().startsWith("com/tom_roush/")&&!e.getName().startsWith("org/jsoup/")&&!e.getName().startsWith("org/bouncycastle/")&&!e.getName().startsWith("j$/"))continue;
 byte[] b=z.getInputStream(e).readAllBytes();
 ClassReader r=new ClassReader(b);
 ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_FRAMES);
 try {r.accept(w,ClassReader.SKIP_FRAMES);b=w.toByteArray();n++;}
 catch(Throwable t){System.out.println(e.getName()+" "+t);}
 o.putNextEntry(new ZipEntry(e.getName()));o.write(b);o.closeEntry();
 }
 }
 System.out.println(n+" frame rebuilds");
}}
