package org.longprogramming.partita;

import android.content.Context;
import android.graphics.*;
import android.view.*;
import org.json.*;

/** A static, cached eight-bar page. Only the playhead moves during playback. */
final class Roll extends View {
    private final int[] colors = {0xffffd085,0xff91d9c3,0xfff69c87,0xffb2bdf3};
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float d = getResources().getDisplayMetrics().density;
    private JSONObject score;
    private Bitmap page;
    private int start=-1, bars, span;
    private float fraction;
    interface Seek { void to(float at); }
    Seek seek;
    Roll(Context c) {
        super(c);
        setContentDescription("Piano roll. Tap a note to seek.");
    }
    void display(JSONObject value, float at) {
        int count=value.optJSONArray("bars").length();
        int first=Math.min(count-1,(int)(at*count))/8*8;
        if (score!=value || first!=start) {
            score=value; bars=count; start=first; span=Math.min(8,count-start);
            page=null;
        }
        fraction=at;
        invalidate();
    }
    @Override public boolean onTouchEvent(MotionEvent event) {
        if (event.getAction()==MotionEvent.ACTION_UP && score!=null) {
            performClick();
            seek.to((start+Math.max(0,Math.min(1,event.getX()/getWidth()))*span)/bars);
        }
        return true;
    }
    @Override public boolean performClick() { super.performClick(); return true; }
    @Override protected void onSizeChanged(int w,int h,int oldW,int oldH) { page=null; }
    private void drawPage(int w,int h) {
        page=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        Canvas c=new Canvas(page);
        paint.setStrokeWidth(d*.6f);
        paint.setColor(0x24ffffff);
        for (int i=0;i<=span;i++) c.drawLine(i*w/span,0,i*w/span,h,paint);
        for (int i=1;i<5;i++) c.drawLine(0,i*h/5,w,i*h/5,paint);
        JSONArray notes=score.optJSONArray("notes");
        float ticks=score.optInt("total")/(float)bars;
        float unit=w/(span*ticks);
        int lo=127,hi=0;
        for (int i=0;i<notes.length();i++) {
            int pitch=notes.optJSONArray(i).optInt(2);
            lo=Math.min(lo,pitch);
            hi=Math.max(hi,pitch);
        }
        for (int i=0;i<notes.length();i++) {
            JSONArray n=notes.optJSONArray(i);
            float left=(n.optInt(0)-start*ticks)*unit;
            float right=left+n.optInt(1)*unit;
            if (right<0 || left>w) continue;
            float y=5*d+(hi-n.optInt(2))*(h-10*d)/Math.max(1,hi-lo);
            paint.setColor(colors[n.optInt(3)%4]);
            c.drawRoundRect(left,y-1.65f*d,Math.max(left+d,right-.45f*d),y+1.65f*d,d,d,paint);
        }
    }
    @Override protected void onDraw(Canvas canvas) {
        if (score==null) return;
        if (page==null) drawPage(getWidth(),getHeight());
        canvas.drawBitmap(page,0,0,null);
        float x=(fraction*bars-start)*getWidth()/span;
        paint.setColor(0xfffaf8ef);
        paint.setStrokeWidth(1.3f*d);
        canvas.drawLine(x,0,x,getHeight(),paint);
    }
}
