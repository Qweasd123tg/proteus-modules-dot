"""Run exact QR camera/document bitmap branch with a JVM and Android/ZXing doubles."""
from pathlib import Path
import sys, subprocess,tempfile
a,b=(Path(f).read_text() for f in sys.argv[1:3])
def branch(s,name):
    src=s[s.index('    static void result('):s.index('                android.net.Uri uri=')]
    return src.replace('void result(',f'void {name}(',1)+'''                throw new AssertionError("not QR");
            }catch(Exception e){picked(kind,token,"error",null);}
        }).start();
    }
'''
fixture=r'''
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
class Fixture {
    static final int PICK_FILE=51,PICK_QR=52,SCAN=53;
    static class Bitmap {
        final int type; volatile int freed=0;
        Bitmap(int type){this.type=type;}
        int getWidth(){return type==1?2200:4;}
        int getHeight(){return type==1?2000:3;}
        void recycle(){freed++;}
        void getPixels(int[] result,int a,int b,int c,int d,int w,int h){
            if(type==2)throw new IllegalStateException("ordinary platform read error");
            if(result.length!=12||freed!=0)throw new AssertionError();
        }
    }
    static class Context { Object getContentResolver(){return this;} }
    static class Intent {
        final Bitmap img;
        Intent(Bitmap img){this.img=img;}
        Map<String,Bitmap> getExtras(){return Collections.singletonMap("data",img);}
        Bitmap getData(){return img;}
    }
    static class ImageDecoder {
        static final int ALLOCATOR_SOFTWARE=1;
        void setAllocator(int a){}
        void setTargetSampleSize(int i){}
        ImageDecoder getSize(){return this;}
        int getWidth(){return 4;}
        int getHeight(){return 3;}
        interface Header {void accept(ImageDecoder a,ImageDecoder b,Bitmap c);}
        static Bitmap createSource(Object resolver,Bitmap bitmap){return bitmap;}
        static Bitmap decodeBitmap(Bitmap bitmap,Header callback){
            callback.accept(new ImageDecoder(),new ImageDecoder(),bitmap);return bitmap;
        }
    }
    record RGBLuminanceSource(int w,int h,int[] pixels){}
    record HybridBinarizer(RGBLuminanceSource rgb){}
    record BinaryBitmap(HybridBinarizer b){}
    static class QRCodeReader {
        QRCodeReader decode(BinaryBitmap b){return this;}
        String getText(){return "fixture QR";}
    }
    record Reply(int kind,long token,String name,byte[] data){}
    static final BlockingQueue<Reply> replies=new LinkedBlockingQueue<>();
    static void picked(int kind,long token,String name,byte[] data){replies.add(new Reply(kind,token,name,data));}
    @METHODS@
    public static void main(String[] arg)throws Exception{
        int count=0;
        for(boolean modern:new boolean[]{false,true})
          for(int kind:new int[]{SCAN,PICK_QR})
           for(int mode=0;mode<4;mode++){
            Bitmap bitmap=mode==3?null:new Bitmap(mode);
            var i=new Intent(bitmap);long token=++count;
            if(modern)after(new Context(),kind,token,i);else before(new Context(),kind,token,i);
            var result=replies.poll(2,TimeUnit.SECONDS);
            if(result==null||result.kind()!=kind||result.token()!=token)throw new AssertionError();
            if(mode==0){
              if(!result.name().isEmpty()||!new String(result.data(),java.nio.charset.StandardCharsets.UTF_8).equals("fixture QR"))throw new AssertionError();
            } else if(!result.name().equals("error")||result.data()!=null)throw new AssertionError();
            if(bitmap!=null && bitmap.freed!=(mode==0||modern?1:0))throw new AssertionError("recycle count "+bitmap.freed);
           }
        System.out.println("ANDROID_QR_BITMAP_JVM_CASES="+count);
    }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    java=Path(tmp)/'Fixture.java'
    java.write_text(fixture.replace('@METHODS@',branch(a,'before')+branch(b,'after')))
    run=subprocess.run(['java',str(java)],text=True,capture_output=True,timeout=20)
    assert run.returncode==0 and 'ANDROID_QR_BITMAP_JVM_CASES=16' in run.stdout,(run.stdout,run.stderr)
    print(run.stdout,end='')
