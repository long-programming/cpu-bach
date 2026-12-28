package org.longprogramming.partita;

import android.content.Context;
import com.google.android.gms.cast.CastMediaControlIntent;
import com.google.android.gms.cast.framework.*;
import java.util.List;

public final class PartitaCastOptions implements OptionsProvider {
    static final String ID=CastMediaControlIntent.DEFAULT_MEDIA_RECEIVER_APPLICATION_ID;

    @Override public CastOptions getCastOptions(Context app) {
        // ConcertService owns transport controls. Served URLs expire with this session.
        return new CastOptions.Builder().setReceiverApplicationId(ID)
            .setStopReceiverApplicationWhenEndingSession(true).setResumeSavedSession(false)
            .setEnableReconnectionService(false).setCastMediaOptions(null).build();
    }
    @Override public List<SessionProvider> getAdditionalSessionProviders(Context app) { return null; }
}
