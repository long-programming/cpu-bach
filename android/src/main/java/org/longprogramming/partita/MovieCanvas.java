package org.longprogramming.partita;

import android.graphics.*;
import android.opengl.*;
import android.view.Surface;
import java.nio.*;
import org.json.*;
import static android.opengl.EGL14.*;
import static android.opengl.GLES20.*;

/** Off-screen Canvas layers uploaded to a timestamped codec surface. */
final class MovieCanvas implements AutoCloseable {
    static final int SIZE=1080;
    private final Bitmap base=Bitmap.createBitmap(SIZE,SIZE,Bitmap.Config.ARGB_8888);
    private final Bitmap frame=Bitmap.createBitmap(SIZE,SIZE,Bitmap.Config.ARGB_8888);
    private final Canvas background=new Canvas(base), canvas=new Canvas(frame);
    private final Paint ink=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final EGLDisplay display=eglGetDisplay(EGL_DEFAULT_DISPLAY);
    private EGLContext context=EGL_NO_CONTEXT;
    private EGLSurface window=EGL_NO_SURFACE;
    private final FloatBuffer vertices=ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder())
            .asFloatBuffer().put(new float[]{-1,-1, 1,-1, -1,1, 1,1});

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException("Cannot draw to the video encoder");
    }

    private static int shader(int type,String code) {
        int id=glCreateShader(type);
        glShaderSource(id,code);
        glCompileShader(id);
        int[] status=new int[1];
        glGetShaderiv(id,GL_COMPILE_STATUS,status,0);
        check(status[0]!=0);
        return id;
    }

    void open(Surface surface) {
        int[] n=new int[1];
        int[] version=new int[2];
        check(eglInitialize(display,version,0,version,1));
        EGLConfig[] configs=new EGLConfig[1];
        int[] attributes={EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,
                EGL_SURFACE_TYPE,EGL_WINDOW_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,
                0x3142,1, // EGL_RECORDABLE_ANDROID
                EGL_NONE};
        check(eglChooseConfig(display,attributes,0,configs,0,1,n,0) && n[0]>0);
        context=eglCreateContext(display,configs[0],EGL_NO_CONTEXT,
                new int[]{EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE},0);
        check(context!=EGL_NO_CONTEXT);
        window=eglCreateWindowSurface(display,configs[0],surface,new int[]{EGL_NONE},0);
        check(window!=EGL_NO_SURFACE && eglMakeCurrent(display,window,window,context));
        int program=glCreateProgram();
        glAttachShader(program,shader(GL_VERTEX_SHADER,
                "attribute vec2 p; varying mediump vec2 uv; void main(){gl_Position=vec4(p,0.,1.);uv=.5+p*vec2(.5,-.5);}"));
        glAttachShader(program,shader(GL_FRAGMENT_SHADER,
                "precision mediump float; uniform sampler2D img; varying mediump vec2 uv; void main(){gl_FragColor=texture2D(img,uv);}"));
        glLinkProgram(program);
        glGetProgramiv(program,GL_LINK_STATUS,n,0);
        check(n[0]!=0);
        glUseProgram(program);
        int pos=glGetAttribLocation(program,"p");
        glEnableVertexAttribArray(pos);
        vertices.rewind();
        glVertexAttribPointer(pos,2,GL_FLOAT,false,0,vertices);
        glGenTextures(1,n,0);
        glBindTexture(GL_TEXTURE_2D,n[0]);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        GLUtils.texImage2D(GL_TEXTURE_2D,0,frame,0);
        glViewport(0,0,SIZE,SIZE);
        check(glGetError()==GL_NO_ERROR);
    }

    private void draw(Canvas target,JSONArray ops) throws JSONException {
        for (int i=0;i<ops.length();i++) {
            JSONArray op=ops.getJSONArray(i);
            float x=(float)op.getDouble(1), y=(float)op.getDouble(2);
            ink.setColor(Color.parseColor("#"+op.getString(5)));
            if (op.getInt(0)==0) {
                int r=op.getInt(6);
                target.drawRoundRect(x,y,x+(float)op.getDouble(3),y+(float)op.getDouble(4),r,r,ink);
            } else {
                String text=op.getString(3);
                int style=op.getInt(6);
                ink.setTypeface(style==2?Typeface.SERIF:style==1?Typeface.DEFAULT_BOLD:Typeface.DEFAULT);
                ink.setTextAlign(op.getBoolean(8)?Paint.Align.RIGHT:Paint.Align.LEFT);
                ink.setTextSize(op.getInt(4));
                float width=ink.measureText(text);
                if (width>op.getInt(7)) ink.setTextSize(ink.getTextSize()*op.getInt(7)/width);
                target.drawText(text,x,y-(ink.ascent()+ink.descent())/2,ink);
            }
        }
    }

    void render(String commands,long nanos) throws JSONException {
        JSONArray layers=new JSONArray(commands);
        if (!layers.isNull(0)) {
            ink.setAlpha(255);
            ink.setShader(new RadialGradient(300,370,980,new int[]{0xff103635,0xff0a2223,0xff051417},
                    new float[]{0,.6f,1},Shader.TileMode.CLAMP));
            background.drawPaint(ink);
            ink.setShader(null);
            draw(background,layers.getJSONArray(0));
        }
        canvas.drawBitmap(base,0,0,null);
        draw(canvas,layers.getJSONArray(1));
        GLUtils.texSubImage2D(GL_TEXTURE_2D,0,0,0,frame);
        glDrawArrays(GL_TRIANGLE_STRIP,0,4);
        check(glGetError()==GL_NO_ERROR);
        check(EGLExt.eglPresentationTimeANDROID(display,window,nanos));
        check(eglSwapBuffers(display,window));
    }

    @Override public void close() {
        eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
        if (window!=EGL_NO_SURFACE) eglDestroySurface(display,window);
        if (context!=EGL_NO_CONTEXT) eglDestroyContext(display,context);
        eglReleaseThread();
        eglTerminate(display);
        base.recycle();
        frame.recycle();
    }
}
