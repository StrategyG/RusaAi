import org.objectweb.asm.*;
import java.util.zip.*;
import java.io.*;
import java.util.*;
public class FixAsm {
 public static void main(String[] args)throws Exception{
   try(ZipFile z=new ZipFile("framed8.jar");ZipOutputStream out=new ZipOutputStream(new FileOutputStream("compatible.jar"))){
    for(ZipEntry e:Collections.list(z.entries())){
     byte[] b=z.getInputStream(e).readAllBytes();
     if(e.getName().startsWith("id/rusaai/") || e.getName().startsWith("org/jsoup/") || e.getName().startsWith("com/tom_roush/")){
       ClassReader r=new ClassReader(b);
       ClassWriter w=new ClassWriter(0);
       r.accept(new ClassVisitor(Opcodes.ASM9,w){
         public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] exc){
           return new MethodVisitor(Opcodes.ASM9,super.visitMethod(flags,name,desc,sig,exc)){
             public void visitMethodInsn(int op,String owner,String method,String descriptor,boolean itf){
               if(op==Opcodes.INVOKESTATIC&&owner.startsWith("java/")){
                 try{itf=Class.forName(owner.replace('/','.'),false,getClass().getClassLoader()).isInterface();}
                 catch(ClassNotFoundException ignored){}
               }
               super.visitMethodInsn(op,owner,method,descriptor,itf);
             }
           };
         }
       },0); b=w.toByteArray();
     }
     out.putNextEntry(new ZipEntry(e.getName()));out.write(b);out.closeEntry();
    }
   }
 }
}
