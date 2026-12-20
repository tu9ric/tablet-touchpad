package org.example.tabletpad;
import android.graphics.Bitmap;
import java.io.*;
import java.util.concurrent.*;
/** Diagnostic exports never compress images or write files on the interaction thread. */
final class LayoutCheckIO {
 private static final ExecutorService worker=Executors.newSingleThreadExecutor(r->{Thread t=new Thread(r,"layout-export");t.setDaemon(true);return t;});
 static void bitmap(Bitmap bitmap,File file){worker.execute(()->{try(FileOutputStream output=new FileOutputStream(file)){bitmap.compress(Bitmap.CompressFormat.PNG,100,output);}catch(IOException e){android.util.Log.e("TabletPadLayoutCheck","Image export failed",e);}finally{bitmap.recycle();}});}
 static void text(String report,File file){worker.execute(()->{try(FileOutputStream output=new FileOutputStream(file)){output.write(report.getBytes("UTF-8"));}catch(IOException e){android.util.Log.e("TabletPadLayoutCheck","Report export failed",e);}});}
}
