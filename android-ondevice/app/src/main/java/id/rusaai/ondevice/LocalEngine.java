package id.rusaai.ondevice;

import android.app.Activity;
import android.content.Context;
import com.google.mediapipe.tasks.genai.llminference.*;
import id.rusaai.models.ModelSetup;
import java.io.File;

/** Native model boundary. Policy, budgets and user consent stay outside inference. */
final class LocalEngine {
    final LlmInference engine;
    final LlmInferenceSession initial;

    private LocalEngine(LlmInference engine, LlmInferenceSession initial) {
        this.engine=engine;
        this.initial=initial;
    }

    static boolean split(Context c) {
        return "id.rusaai.ondevice.modeltrial01".equals(c.getPackageName());
    }

    static File file(Context c) {
        return split(c) ? ModelSetup.current(c,"task") : new File(c.getFilesDir(),Logic.MODEL_ASSET_333);
    }

    // Android can recreate a native screen directly after process death.
    static void restoreIfConfigured(Activity activity){
        if(split(activity) && android.os.Build.VERSION.SDK_INT>=28 &&
            activity.getSharedPreferences("rusa_model_policy_v1",0).contains("wifi") &&
            file(activity)==null) {
            ModelSetup.offer(activity,"task",()->{});
        }
    }

    static void manage(Activity a,Runnable ready) {
        if (split(a)) ModelSetup.manage(a,"task",ready);
    }

    static LocalEngine open(Context c,File f,int budget,String level) throws Exception {
        boolean trial=split(c);
        if (trial && !f.equals(file(c))) throw new IllegalStateException("Model berubah. Coba lagi.");
        if (trial) ModelSetup.testing(c,"task",f);
        LlmInference engine=null;
        LlmInferenceSession initial=null;
        try {
            LlmInference.LlmInferenceOptions opts=LlmInference.LlmInferenceOptions.builder()
                .setModelPath(f.getAbsolutePath()).setMaxTokens(budget).setMaxTopK(40).build();
            engine=LlmInference.createFromOptions(c.getApplicationContext(),opts);
            initial=session(engine,level);
            if (trial) ModelSetup.accepted(c,"task",f);
            return new LocalEngine(engine,initial);
        } catch (Exception | LinkageError e) {
            if (initial!=null) try { initial.close(); } catch(Exception | LinkageError ignored){}
            if (engine!=null) try { engine.close(); } catch(Exception | LinkageError ignored){}
            if (trial) {
                if(e instanceof LinkageError || e instanceof java.util.concurrent.CancellationException
                    || Thread.currentThread().isInterrupted()) ModelSetup.unavailable(c,"task",f);
                else ModelSetup.rejected(c,"task",f);
            }
            throw e;
        }
    }

    static LlmInferenceSession session(LlmInference engine,String level) {
        String[] lvl=Logic.levelKekuatan339(level);
        return LlmInferenceSession.createFromOptions(engine,LlmInferenceSession.LlmInferenceSessionOptions.builder()
            .setTopK(Integer.parseInt(lvl[7])).setTemperature(Float.parseFloat(lvl[6]))
            .setGraphOptions(GraphOptions.builder().setIncludeTokenCostCalculator(true).build())
            .setRandomSeed(42).build());
    }

    static LlmInferenceSession worker(LlmInference engine) {
        return LlmInferenceSession.createFromOptions(engine,LlmInferenceSession.LlmInferenceSessionOptions.builder()
            .setTopK(40).setTemperature(0.7f).setRandomSeed(42).build());
    }
}
