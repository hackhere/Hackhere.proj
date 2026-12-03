/// Image paths. Replace a file in lib/assets (same name) or change a path here.
/// `AppImage` also accepts http(s) URLs.
abstract final class AppAssets {
  static const _images = 'lib/assets/images';
  static const _panoramas = 'lib/assets/panoramas';

  static const heroBackground = '$_images/hero_background.webp';
  static const hotelCoimbatore = '$_images/hotel_coimbatore.webp';
  static const hotelChennai = '$_images/hotel_chennai.webp';
  static const hotelBangalore = '$_images/hotel_bangalore.webp';
  static const hotelGoa = '$_images/hotel_goa.webp';
  static const homepageHotelModel =
      'lib/assets/models/homepage_hotel_3d_model.glb';
  static const hotelRoomPanorama = '$_panoramas/hotel_room_360.webp';
}
