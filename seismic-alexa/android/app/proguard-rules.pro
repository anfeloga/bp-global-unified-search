# El servicio lo instancia el sistema por nombre: R8 no puede verlo referenciado.
-keep class com.sismo.alexabridge.SeismicListenerService { *; }

# OkHttp trae referencias opcionales a Conscrypt/BouncyCastle que no usamos.
-dontwarn okhttp3.internal.platform.**
-dontwarn org.conscrypt.**
-dontwarn org.bouncycastle.**
-dontwarn org.openjsse.**
