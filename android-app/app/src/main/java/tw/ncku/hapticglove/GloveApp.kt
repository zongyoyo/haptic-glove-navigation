package tw.ncku.hapticglove

import android.app.Application
import tw.ncku.hapticglove.glove.GloveController

class GloveApp : Application() {
    override fun onCreate() {
        super.onCreate()
        GloveController.init(this)
    }
}
