package com.pingtouge.stock;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.net.Uri;
import android.net.nsd.NsdManager;
import android.net.nsd.NsdServiceInfo;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.CancellationSignal;
import android.os.ParcelFileDescriptor;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintManager;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Base64;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.activity.result.ActivityResult;
import androidx.core.content.ContextCompat;
import androidx.core.content.FileProvider;
import android.media.ExifInterface;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Local device functions only. No Huabao server, push account or update credentials. */
@CapacitorPlugin(name="PingtougeNative", permissions={
    @Permission(alias="location", strings={Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION}),
    @Permission(alias="camera", strings={Manifest.permission.CAMERA}),
    @Permission(alias="microphone", strings={Manifest.permission.RECORD_AUDIO})
})
public class PingtougeNativePlugin extends Plugin {
    private File cameraFile;
    private boolean cameraBusy=false,saveBusy=false,locationBusy=false,scanBusy=false;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final List<WebView> printViews=new ArrayList<>();
    private boolean granted(String p){return ContextCompat.checkSelfPermission(getContext(),p)==PackageManager.PERMISSION_GRANTED;}
    private boolean locationGranted(){return granted(Manifest.permission.ACCESS_FINE_LOCATION)||granted(Manifest.permission.ACCESS_COARSE_LOCATION);}
    private JSObject permissions(){
        JSObject r=new JSObject();
        r.put("location",locationGranted()?"granted":getPermissionState("location").toString());
        r.put("camera",getPermissionState("camera").toString());
        r.put("microphone",getPermissionState("microphone").toString());return r;
    }
    @PluginMethod public void checkPerms(PluginCall call){call.resolve(permissions());}
    @PluginMethod public void requestPerms(PluginCall call){
        JSArray list=call.getArray("list",new JSArray());List<String> aliases=new ArrayList<>();
        for(int i=0;i<list.length();i++){
            String k=list.optString(i);
            if(!java.util.Arrays.asList("location","camera","microphone").contains(k)){call.reject("Invalid permission");return;}
            if((k.equals("location")&&!locationGranted())||(!k.equals("location")&&getPermissionState(k)!=PermissionState.GRANTED))aliases.add(k);
        }
        if(aliases.isEmpty()){call.resolve(permissions());return;}
        requestPermissionForAliases(aliases.toArray(new String[0]),call,"permissionResult");
    }
    @PermissionCallback private void permissionResult(PluginCall call){call.resolve(permissions());}
    @PluginMethod public void openAppSettings(PluginCall call){getActivity().startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getContext().getPackageName())));call.resolve();}
    @PluginMethod public void openLocationSettings(PluginCall call){getActivity().startActivity(new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS));call.resolve();}
    @PluginMethod public void openLink(PluginCall call){
        Uri uri=Uri.parse(call.getString("url",""));
        if(!"https".equals(uri.getScheme())||uri.getHost()==null){call.reject("Only HTTPS links are supported");return;}
        try{getActivity().startActivity(new Intent(Intent.ACTION_VIEW,uri));call.resolve();}catch(Exception e){call.reject("No browser available");}
    }

    @PluginMethod public void getLocation(PluginCall call){
        if(!locationGranted()){call.reject("DENIED: location permission required");return;}
        if(locationBusy){call.reject("Location request already active");return;}locationBusy=true;
        getActivity().runOnUiThread(()->{
            LocationManager manager=(LocationManager)getContext().getSystemService(Context.LOCATION_SERVICE);
            if(manager==null){locationBusy=false;call.reject("Location unavailable");return;}
            List<String> providers=new ArrayList<>();
            if(granted(Manifest.permission.ACCESS_FINE_LOCATION)&&manager.isProviderEnabled(LocationManager.GPS_PROVIDER))providers.add(LocationManager.GPS_PROVIDER);
            if(manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER))providers.add(LocationManager.NETWORK_PROVIDER);
            if(providers.isEmpty()){locationBusy=false;call.reject("OFF: enable GPS / location");return;}
            final boolean[] done={false};final Location[] best={null};final Runnable[] timeout={null};
            LocationListener listener=new LocationListener(){
                private void finish(Location loc){
                    if(done[0])return;done[0]=true;locationBusy=false;manager.removeUpdates(this);handler.removeCallbacks(timeout[0]);
                    if(loc==null){call.reject("Location timed out; move outdoors and retry");return;}
                    JSObject r=new JSObject();r.put("lat",loc.getLatitude());r.put("lng",loc.getLongitude());r.put("acc",loc.getAccuracy());r.put("t",loc.getTime());call.resolve(r);
                }
                @Override public void onLocationChanged(Location loc){if(best[0]==null||loc.getAccuracy()<best[0].getAccuracy())best[0]=loc;if(loc.getAccuracy()<=50)finish(loc);}
                @Override public void onProviderDisabled(String p){}
                @Override public void onProviderEnabled(String p){}
                @Override public void onStatusChanged(String p,int s,Bundle b){}
            };
            timeout[0]=()->{
                if(done[0])return;done[0]=true;locationBusy=false;manager.removeUpdates(listener);
                Location loc=best[0];if(loc==null){call.reject("Location timed out; move outdoors and retry");return;}
                JSObject r=new JSObject();r.put("lat",loc.getLatitude());r.put("lng",loc.getLongitude());r.put("acc",loc.getAccuracy());r.put("t",loc.getTime());call.resolve(r);
            };
            try{
                for(String p:providers){Location last=manager.getLastKnownLocation(p);if(last!=null&&System.currentTimeMillis()-last.getTime()<30000&&(best[0]==null||last.getAccuracy()<best[0].getAccuracy()))best[0]=last;manager.requestLocationUpdates(p,0,0,listener,Looper.getMainLooper());}
                handler.postDelayed(timeout[0],Math.max(2000,Math.min(20000,call.getInt("timeout",12000))));
            }catch(SecurityException e){done[0]=true;locationBusy=false;manager.removeUpdates(listener);call.reject("DENIED: location permission changed");}
        });
    }
    @PluginMethod public void capturePhoto(PluginCall call){
        if(getPermissionState("camera")!=PermissionState.GRANTED){call.reject("DENIED: camera permission required");return;}
        if(cameraBusy){call.reject("Camera already active");return;}
        try{
            File dir=new File(getContext().getCacheDir(),"ptg-camera");if(!dir.exists()&&!dir.mkdirs())throw new Exception("Camera folder unavailable");
            cameraFile=File.createTempFile("photo-",".jpg",dir);
            Uri uri=FileProvider.getUriForFile(getContext(),getContext().getPackageName()+".fileprovider",cameraFile);
            Intent intent=new Intent(MediaStore.ACTION_IMAGE_CAPTURE);intent.putExtra(MediaStore.EXTRA_OUTPUT,uri);intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION);
            cameraBusy=true;startActivityForResult(call,intent,"photoResult");
        }catch(Exception e){cameraBusy=false;call.reject("Camera could not open: "+e.getMessage());}
    }
    @ActivityCallback private void photoResult(PluginCall call,ActivityResult result){
        cameraBusy=false;if(call==null)return;
        File file=cameraFile;cameraFile=null;
        if(result.getResultCode()!=Activity.RESULT_OK||file==null){if(file!=null)file.delete();call.reject("CANCELLED");return;}
        try{
            BitmapFactory.Options bounds=new BitmapFactory.Options();bounds.inJustDecodeBounds=true;BitmapFactory.decodeFile(file.getPath(),bounds);
            if(bounds.outWidth<=0||bounds.outHeight<=0)throw new Exception("Invalid camera image");
            BitmapFactory.Options opts=new BitmapFactory.Options();opts.inSampleSize=1;while(Math.max(bounds.outWidth,bounds.outHeight)/opts.inSampleSize>2200)opts.inSampleSize*=2;
            Bitmap bitmap=BitmapFactory.decodeFile(file.getPath(),opts);if(bitmap==null)throw new Exception("Image could not load");
            ExifInterface exif=new ExifInterface(file.getAbsolutePath());int orientation=exif.getAttributeInt(ExifInterface.TAG_ORIENTATION,ExifInterface.ORIENTATION_NORMAL);Matrix matrix=new Matrix();
            if(orientation==ExifInterface.ORIENTATION_ROTATE_90)matrix.postRotate(90);else if(orientation==ExifInterface.ORIENTATION_ROTATE_180)matrix.postRotate(180);else if(orientation==ExifInterface.ORIENTATION_ROTATE_270)matrix.postRotate(270);
            if(!matrix.isIdentity()){Bitmap rotated=Bitmap.createBitmap(bitmap,0,0,bitmap.getWidth(),bitmap.getHeight(),matrix,true);bitmap.recycle();bitmap=rotated;}
            ByteArrayOutputStream out=new ByteArrayOutputStream();bitmap.compress(Bitmap.CompressFormat.JPEG,85,out);bitmap.recycle();
            JSObject r=new JSObject();r.put("dataUrl","data:image/jpeg;base64,"+Base64.encodeToString(out.toByteArray(),Base64.NO_WRAP));call.resolve(r);
        }catch(Exception e){call.reject("Camera image failed: "+e.getMessage());}finally{file.delete();}
    }
    @PluginMethod public void saveFile(PluginCall call){
        String name=call.getString("name","export.bin"),data=call.getString("data","");
        if(saveBusy){call.reject("File picker already active");return;}
        if(name.length()>180||name.contains("/")||name.contains("\\")||data.isEmpty()||data.length()>48*1024*1024){call.reject("Invalid file or file too large");return;}
        Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT);intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType(call.getString("mime","application/octet-stream").split(";")[0]);intent.putExtra(Intent.EXTRA_TITLE,name);
        saveBusy=true;try{startActivityForResult(call,intent,"saveResult");}catch(Exception e){saveBusy=false;call.reject("Save picker unavailable");}
    }
    @ActivityCallback private void saveResult(PluginCall call,ActivityResult result){
        saveBusy=false;if(call==null)return;
        if(result.getResultCode()!=Activity.RESULT_OK||result.getData()==null||result.getData().getData()==null){call.reject("CANCELLED");return;}
        Uri uri=result.getData().getData();
        try(OutputStream output=getContext().getContentResolver().openOutputStream(uri,"wt")){
            if(output==null)throw new Exception("Cannot write selected file");output.write(Base64.decode(call.getString("data",""),Base64.DEFAULT));
            JSObject r=new JSObject();r.put("saved",true);call.resolve(r);
        }catch(Exception e){call.reject("File save failed: "+e.getMessage());}
    }
    @PluginMethod public void printHtml(PluginCall call){
        String html=call.getString("html","");if(html.isEmpty()||html.length()>8*1024*1024){call.reject("Invalid print document");return;}
        getActivity().runOnUiThread(()->{
            WebView view=new WebView(getContext());view.getSettings().setJavaScriptEnabled(false);view.getSettings().setAllowFileAccess(false);view.getSettings().setBlockNetworkLoads(true);printViews.add(view);
            view.setWebViewClient(new WebViewClient(){@Override public void onPageFinished(WebView v,String u){
                PrintManager manager=(PrintManager)getContext().getSystemService(Context.PRINT_SERVICE);
                if(manager==null){printViews.remove(view);view.destroy();call.reject("Android print service unavailable");return;}
                PrintDocumentAdapter delegate=view.createPrintDocumentAdapter(call.getString("name","平头哥单据"));
                PrintDocumentAdapter adapter=new PrintDocumentAdapter(){
                    @Override public void onStart(){delegate.onStart();}
                    @Override public void onLayout(PrintAttributes a,PrintAttributes b,CancellationSignal c,LayoutResultCallback d,Bundle e){delegate.onLayout(a,b,c,d,e);}
                    @Override public void onWrite(android.print.PageRange[] p,ParcelFileDescriptor f,CancellationSignal c,WriteResultCallback r){delegate.onWrite(p,f,c,r);}
                    @Override public void onFinish(){delegate.onFinish();printViews.remove(view);view.destroy();}
                };
                manager.print(call.getString("name","平头哥单据"),adapter,new PrintAttributes.Builder().build());call.resolve();
            }});view.loadDataWithBaseURL("https://localhost/",html,"text/html","UTF-8",null);
        });
    }
    @PluginMethod public void findPrinters(PluginCall call){
        if(scanBusy){call.reject("Printer search already active");return;}scanBusy=true;
        getActivity().runOnUiThread(()->{
            NsdManager manager=(NsdManager)getContext().getSystemService(Context.NSD_SERVICE);Map<String,JSObject> found=new LinkedHashMap<>();List<NsdManager.DiscoveryListener> listeners=new ArrayList<>();
            if(manager==null){scanBusy=false;JSObject result=new JSObject();result.put("printers",new JSArray());call.resolve(result);return;}
            WifiManager wifi=(WifiManager)getContext().getApplicationContext().getSystemService(Context.WIFI_SERVICE);WifiManager.MulticastLock lock=wifi==null?null:wifi.createMulticastLock("ptg-printers");if(lock!=null){lock.setReferenceCounted(false);try{lock.acquire();}catch(Exception ignored){}}
            for(String type:java.util.Arrays.asList("_ipp._tcp.","_ipps._tcp.","_pdl-datastream._tcp.","_printer._tcp.")){
                NsdManager.DiscoveryListener listener=new NsdManager.DiscoveryListener(){
                    @Override public void onDiscoveryStarted(String t){}
                    @Override public void onDiscoveryStopped(String t){}
                    @Override public void onStartDiscoveryFailed(String t,int e){}
                    @Override public void onStopDiscoveryFailed(String t,int e){}
                    @Override public void onServiceFound(NsdServiceInfo service){JSObject p=new JSObject();p.put("name",service.getServiceName());p.put("type",service.getServiceType());synchronized(found){found.put(service.getServiceName()+service.getServiceType(),p);}}
                    @Override public void onServiceLost(NsdServiceInfo s){}
                };listeners.add(listener);try{manager.discoverServices(type,NsdManager.PROTOCOL_DNS_SD,listener);}catch(Exception ignored){}
            }
            handler.postDelayed(()->{for(NsdManager.DiscoveryListener l:listeners)try{manager.stopServiceDiscovery(l);}catch(Exception ignored){}if(lock!=null&&lock.isHeld())lock.release();JSArray list=new JSArray();synchronized(found){for(JSObject p:found.values())list.put(p);}JSObject result=new JSObject();result.put("printers",list);scanBusy=false;call.resolve(result);},Math.max(2000,Math.min(10000,call.getInt("timeout",6000))));
        });
    }
}
