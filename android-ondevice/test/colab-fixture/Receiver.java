package id.rusaai.qc.colab;
import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;

public final class Receiver extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        String uri=getIntent().getDataString();
        Log.i("RusaAiColabFixture", "RECEIVED " + uri);
        TextView view=new TextView(this);
        view.setText("RusaAi Colab offline QC receiver");
        setContentView(view);
        // Test-only app: no network permission, no Google account, no intent forwarding.
    }
}
