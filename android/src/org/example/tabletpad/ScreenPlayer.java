package org.example.tabletpad;
import android.media.*;
import android.view.Surface;
import java.io.*;
import java.net.*;
import java.nio.ByteBuffer;
import java.util.*;

final class ScreenPlayer implements Closeable {
 interface Listener{void ready(int width,int height);void rendered(long frames);void failed(String reason);}
 private volatile boolean running=true;private Socket socket;private MediaCodec decoder;private Surface surface;
 private Thread thread,drain;private Listener listener;private long frames;
 ScreenPlayer(Surface target,String code,String mode,Listener callback){surface=target;listener=callback;thread=new Thread(()->run(code,mode),"usb-screen-decoder");thread.start();}
 private String line(InputStream in)throws IOException{ByteArrayOutputStream b=new ByteArrayOutputStream();int v;while((v=in.read())!=-1&&v!='\n'){if(b.size()>512)throw new IOException("Bad video header");b.write(v);}if(v==-1)throw new EOFException();return b.toString("US-ASCII");}
 private byte[] parameter(byte[] frame,int wanted){
  for(int i=0;i<frame.length-4;i++){
   int prefix=frame[i]==0&&frame[i+1]==0&&frame[i+2]==1?3:(frame[i]==0&&frame[i+1]==0&&frame[i+2]==0&&frame[i+3]==1?4:0);
   if(prefix==0)continue;int start=i;if((frame[i+prefix]&31)!=wanted){i+=prefix;continue;}
   for(int end=i+prefix+1;end<frame.length-3;end++)if(frame[end]==0&&frame[end+1]==0&&(frame[end+2]==1||(frame[end+2]==0&&frame[end+3]==1)))return Arrays.copyOfRange(frame,start,end);
   return Arrays.copyOfRange(frame,start,frame.length);
  }return null;
 }
 private void run(String code,String mode){
  try {
   socket=new Socket();socket.setTcpNoDelay(true);socket.connect(new InetSocketAddress("127.0.0.1",47323),5000);socket.setSoTimeout(10000);
   OutputStream out=socket.getOutputStream();out.write(("SCREEN|"+code+"|"+mode+"\n").getBytes("US-ASCII"));out.flush();
   DataInputStream in=new DataInputStream(new BufferedInputStream(socket.getInputStream(),131072));String[] header=line(in).split("\\|");
   if(header.length!=4||!header[0].equals("VIDEO"))throw new IOException("Проверьте код и USB-приёмник");
   int width=Integer.parseInt(header[1]),height=Integer.parseInt(header[2]);long sequence=0;
   while(running){
    int len=in.readInt();if(len<1||len>8*1024*1024)throw new IOException("Invalid video frame");byte[] data=new byte[len];in.readFully(data);
    if(decoder==null){
     byte[] sps=parameter(data,7),pps=parameter(data,8);if(sps==null||pps==null)continue;
     MediaFormat format=MediaFormat.createVideoFormat("video/avc",width,height);format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE,4*1024*1024);
     format.setByteBuffer("csd-0",ByteBuffer.wrap(sps));format.setByteBuffer("csd-1",ByteBuffer.wrap(pps));
     format.setInteger("low-latency",1);format.setInteger("priority",0);format.setInteger("operating-rate",60);
     decoder=MediaCodec.createDecoderByType("video/avc");decoder.configure(format,surface,null,0);decoder.start();listener.ready(width,height);
     drain=new Thread(this::drain,"usb-screen-render");drain.start();
    }
    int slot=-1;while(running&&(slot=decoder.dequeueInputBuffer(10000))<0){}
    if(!running)break;
    if(slot<0)throw new IOException("Decoder input unavailable");
    ByteBuffer input=decoder.getInputBuffer(slot);if(input==null||input.capacity()<data.length)throw new IOException("Video frame too large");input.clear();input.put(data);decoder.queueInputBuffer(slot,0,data.length,sequence++*16667,0);
   }
  }catch(Exception e){if(running)listener.failed(e.getMessage()==null?e.toString():e.getMessage());}
  finally{
   running=false;try{if(socket!=null)socket.close();}catch(IOException ignored){}
   if(drain!=null)try{drain.join(500);}catch(InterruptedException ignored){}
   if(decoder!=null){try{decoder.stop();}catch(Exception ignored){}try{decoder.release();}catch(Exception ignored){}}
   surface.release();
  }
 }
 private void drain(){MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();try{while(running){int index=decoder.dequeueOutputBuffer(info,10000);if(index>=0){decoder.releaseOutputBuffer(index,true);frames++;if(frames==1||frames%60==0)listener.rendered(frames);}}}catch(Exception e){if(running)listener.failed("Декодирование остановлено");}}
 public void close(){running=false;try{if(socket!=null)socket.close();}catch(IOException ignored){}if(thread!=null)thread.interrupt();}
}
