package org.example.tabletpad;
import android.bluetooth.*;
import android.content.Context;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;

final class BleTransport implements Closeable {
 private static final UUID SERVICE=UUID.fromString("d5dfe6c0-6a4b-4a56-9cb1-4ad339793c78"), RX=UUID.fromString("d5dfe6c0-6a4b-4a56-9cb1-4ad339793c79"), TX=UUID.fromString("d5dfe6c0-6a4b-4a56-9cb1-4ad339793c7a");
 private final PipedInputStream input=new PipedInputStream(32768);
 private final PipedOutputStream notifications=new PipedOutputStream(input);
 private final CountDownLatch ready=new CountDownLatch(1);
 private volatile CountDownLatch written;
 private final Semaphore radioWindow=new Semaphore(2);
 private BluetoothGatt gatt;private BluetoothGattCharacteristic rx;private volatile int mtu=23,status=-1;
 BleTransport(Context context,String address)throws IOException {
  BluetoothDevice device=BluetoothAdapter.getDefaultAdapter().getRemoteDevice(address);
  gatt=device.connectGatt(context,false,callback,BluetoothDevice.TRANSPORT_LE);
  try {if(!ready.await(7,TimeUnit.SECONDS)||rx==null){close();throw new IOException("BLE unavailable");}}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException(e);}
 }
 private final BluetoothGattCallback callback=new BluetoothGattCallback(){
  public void onConnectionStateChange(BluetoothGatt g,int s,int state){
   if(state==BluetoothProfile.STATE_CONNECTED){g.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH);if(!g.requestMtu(247))g.discoverServices();}
   else if(state==BluetoothProfile.STATE_DISCONNECTED){ready.countDown();try{notifications.close();}catch(IOException ignored){}CountDownLatch w=written;if(w!=null)w.countDown();}
  }
  public void onMtuChanged(BluetoothGatt g,int m,int s){if(s==BluetoothGatt.GATT_SUCCESS)mtu=m;g.discoverServices();}
  public void onServicesDiscovered(BluetoothGatt g,int s){
   BluetoothGattService service=g.getService(SERVICE);if(service==null){ready.countDown();return;}
   rx=service.getCharacteristic(RX);BluetoothGattCharacteristic tx=service.getCharacteristic(TX);
   if(rx==null||tx==null){rx=null;ready.countDown();return;}
   g.setCharacteristicNotification(tx,true);
   BluetoothGattDescriptor d=tx.getDescriptor(UUID.fromString("00002902-0000-1000-8000-00805f9b34fb"));
   if(d==null){rx=null;ready.countDown();return;}d.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);g.writeDescriptor(d);
  }
  public void onDescriptorWrite(BluetoothGatt g,BluetoothGattDescriptor d,int s){if(s!=BluetoothGatt.GATT_SUCCESS)rx=null;ready.countDown();}
  public void onCharacteristicWrite(BluetoothGatt g,BluetoothGattCharacteristic c,int s){status=s;CountDownLatch w=written;if(w!=null)w.countDown();}
  public void onCharacteristicChanged(BluetoothGatt g,BluetoothGattCharacteristic c){
   byte[] value=c.getValue();
   if(value.length==4&&value[0]=='A'&&value[1]=='C'&&value[2]=='K'&&value[3]=='\n'){radioWindow.release();return;}
   try{notifications.write(value);notifications.flush();}catch(IOException ignored){}
  }
 };
 InputStream input(){return input;}
 OutputStream output(){return new OutputStream(){
  public void write(int b)throws IOException{write(new byte[]{(byte)b});}
  public synchronized void write(byte[] data,int offset,int len)throws IOException{
   while(len>0){int count=Math.min(len,Math.max(20,mtu-3));byte[] chunk=Arrays.copyOfRange(data,offset,offset+count);
    try{if(!radioWindow.tryAcquire(2,TimeUnit.SECONDS))throw new IOException("BLE acknowledgement timeout");}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException(e);}
    CountDownLatch latch=new CountDownLatch(1);written=latch;status=-1;
    rx.setWriteType(BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE);rx.setValue(chunk);
    if(!gatt.writeCharacteristic(rx))throw new IOException("BLE busy");
    try{if(!latch.await(2,TimeUnit.SECONDS)||status!=BluetoothGatt.GATT_SUCCESS)throw new IOException("BLE write failed");}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException(e);}
    offset+=count;len-=count;
   }
  }
 };}
 public void close(){radioWindow.release(4);if(gatt!=null){gatt.disconnect();gatt.close();}try{notifications.close();input.close();}catch(IOException ignored){}}
}
